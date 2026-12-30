`timescale 1ns/1ps
// Testbench for the 32-bit iterative divider.
// Cycle naming: E0 = the edge that samples start_i=1 while idle; E<k> = k-th edge after it.
// Only behaviour fixed by the prompt is exercised:
//   * operands/signed_div_i are held constant from E0 to E32 (zero divisor: E0..E2); at E33 and E34 only the
//     sign-defining inputs (signed_div_i, opdata1_i[31], opdata2_i[31]) may differ (identical at E33 and E34, so
//     both readings of 'the clock edge before ready_o rises' agree); from E35 on everything is random (result must hold)
//   * start_i that drops early is kept low until the result edge (E34, or E2 for a zero divisor)
//   * annul_i is only pulsed at E1..E34 of a non-zero-divisor division (E34 = edge where ready_o would rise),
//     never together with a start of a new division and never while ready_o is 1
//   * reset is changed only right after a clock edge; the cycle in which reset was just asserted is not compared
module tb;
  reg clk = 0;
  always #5 clk = ~clk;                      // posedges at 5, 15, 25, ...

  reg         rst = 1, signed_div_i = 0, start_i = 0, annul_i = 0;
  reg  [31:0] opdata1_i = 0, opdata2_i = 0;
  wire [63:0] result_r, result_d;
  wire        ready_r, ready_d;

  RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                   .start_i(start_i), .annul_i(annul_i), .result_o(result_r), .ready_o(ready_r));
  TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                   .start_i(start_i), .annul_i(annul_i), .result_o(result_d), .ready_o(ready_d));

  // ------------------------------------------------------------------ checker
  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg skip_cyc = 0;

  task automatic check;
    begin
      if (chk_en && !skip_cyc) begin
        samples = samples + 1;
        if (ready_r !== ready_d || result_r !== result_d) begin
          errors = errors + 1;
          if (errors <= 10)
            $display("ERR t=%0t ready %b/%b result %h/%h", $time, ready_r, ready_d, result_r, result_d);
        end
      end
    end
  endtask

  always @(posedge clk) begin
    skip_cyc = 0;
    #4 check();
    #5 check();
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #200000000; $display("TIMEOUT"); $finish; end

  // ------------------------------------------------------------------ stimulus helpers
  reg prev_rst = 1;
  // drive one clock cycle: inputs are set right after the previous edge and sampled by the next edge
  task automatic cyc(input [31:0] a, input [31:0] b, input s, input st, input an, input rs);
    begin
      opdata1_i = a; opdata2_i = b; signed_div_i = s; start_i = st; annul_i = an; rst = rs;
      if (rs && !prev_rst) skip_cyc = 1;
      prev_rst = rs;
      @(posedge clk); #1;
    end
  endtask

  function automatic [31:0] pick(input integer sel);
    begin
      case (sel % 16)
        0:  pick = 32'd0;
        1:  pick = 32'd1;
        2:  pick = 32'hFFFFFFFF;
        3:  pick = 32'h80000000;
        4:  pick = 32'h7FFFFFFF;
        5:  pick = 32'd2;
        6:  pick = 32'hFFFFFFFE;
        7:  pick = 32'h80000001;
        8:  pick = 32'h0000FFFF;
        9:  pick = 32'h00010000;
        10: pick = 32'd10;
        11: pick = 32'hFFFFFFF6;       // -10
        12: pick = 32'h55555555;
        13: pick = 32'hAAAAAAAA;
        14: pick = 32'd3;
        default: pick = 32'hC0000000;
      endcase
    end
  endfunction

  function automatic [31:0] rnd_op(input integer kind);
    reg [31:0] r;
    begin
      r = $urandom;
      case (kind % 8)
        0: rnd_op = r;
        1: rnd_op = r >> ($urandom % 32);                 // varying magnitude
        2: rnd_op = -(r >> ($urandom % 32));              // negative, varying magnitude
        3: rnd_op = r & 32'h000000FF;
        4: rnd_op = pick($urandom);
        5: rnd_op = (32'd1 << ($urandom % 32));
        6: rnd_op = -(32'd1 << ($urandom % 32));
        default: rnd_op = r | 32'h80000000;
      endcase
    end
  endfunction

  // One complete operation.
  //   a, b, s : operands at E0 (held through E32)
  //   hold    : start_i is 1 on E0..E<hold-1>, 0 afterwards
  //   ak/alen : annul_i pulse on E<ak>..E<ak+alen-1> (ak = 0: none); only for non-zero divisors, ak <= 34
  //   alt     : 0 = keep operands at E33/E34, 1 = change the sign-defining inputs there
  //   gap     : number of extra idle cycles after the last edge of the operation
  task automatic div_txn(input [31:0] a, input [31:0] b, input s, input integer hold,
                         input integer ak, input integer alen, input integer alt, input integer gap);
    integer t, tend;
    reg zero, an, st;
    reg [31:0] a33, b33; reg s33;
    reg [31:0] ra, rb; reg rs_;
    integer hold_e, gapx;
    begin
      zero = (b == 32'd0);
      gapx = gap;
      if (ak > 0 && gapx < 1) gapx = 1;     // after an annul, one idle cycle (start_i = 0) before the next start
      hold_e = hold;
      if (ak > 0 && hold_e > ak + 1) hold_e = ak + 1;   // start_i is low again after the annulled edge
      if (zero) tend = (hold_e < 3) ? 2 : hold_e;
      else      tend = (hold_e < 35) ? 34 : hold_e;
      if (ak > 0) tend = ak + alen - 1;
      a33 = a; b33 = b; s33 = s;
      if (alt != 0) begin
        // only the sign-defining inputs change; bits [30:0] stay as they were at E0
        s33 = $urandom;
        a33[31] = $urandom; b33[31] = $urandom;
        if (($urandom & 3) == 0) begin s33 = s; a33 = a; b33 = b; end
        if (b33 == 32'd0) b33 = b;
        // unsigned at E0 but signed at E33: keep the remainder magnitude below 2^31 (divisor <= 2^31), so that
        // the sign handling of its top bit cannot matter
        if (!s && s33 && b > 32'h80000000) s33 = 1'b0;
      end
      for (t = 0; t <= tend; t = t + 1) begin
        st = (t < hold_e);
        an = (ak > 0) && (t >= ak) && (t < ak + alen);
        ra = $urandom; rb = $urandom; rs_ = $urandom;
        if (t <= 32 || (zero && t <= 2)) cyc(a, b, s, st, an, 1'b0);
        else if ((t == 33 || t == 34) && !zero) cyc(a33, b33, s33, st, an, 1'b0);
        else                             cyc(ra, (($urandom & 7) == 0) ? 32'd0 : rb, rs_, st, an, 1'b0);
      end
      for (t = 0; t < gapx; t = t + 1) begin
        ra = $urandom; rb = $urandom; rs_ = $urandom;
        cyc(ra, rb, rs_, 1'b0, (($urandom & 3) == 0), 1'b0);   // annul while idle is harmless
      end
    end
  endtask

  // Reset in the middle of operations.
  //   mode 0: start_i stays 1 across the reset; a new division starts at the first edge without reset
  //           (operands as in the following div_txn call, which is made here with the given hold)
  //   mode 1: start_i falls at the latest when reset ends; the unit must stay idle afterwards
  task automatic rst_txn(input [31:0] a, input [31:0] b, input s, input integer rk, input integer rlen,
                         input integer mode, input integer hold2, input integer gap);
    integer t, lim;
    reg [31:0] ra, rb; reg rs_;
    begin
      if (mode == 0) begin
        for (t = 0; t < rk + rlen; t = t + 1)
          cyc(a, b, s, 1'b1, (t >= rk) ? $urandom : 1'b0, (t >= rk));
        div_txn(a, b, s, hold2, 0, 0, 1, gap);
      end else begin
        lim = (hold2 < rk + rlen) ? hold2 : rk + rlen;
        for (t = 0; t < rk + rlen + 2; t = t + 1) begin
          ra = $urandom; rb = $urandom; rs_ = $urandom;
          if (t <= 32 + rk + rlen) cyc(a, b, s, (t < lim), (t >= rk && t < rk + rlen) ? $urandom : 1'b0, (t >= rk && t < rk + rlen));
          else cyc(ra, rb, rs_, 1'b0, 1'b0, 1'b0);
        end
        for (t = 0; t < gap; t = t + 1) cyc($urandom, $urandom, $urandom, 1'b0, 1'b0, 1'b0);
      end
    end
  endtask

  // ------------------------------------------------------------------ main sequence
  integer i, j, k, n, m;
  reg [31:0] xa, xb;
  reg        xs;

  function automatic integer rgap(input integer dummy);
    integer r;
    begin
      r = $urandom % 8;
      case (r)
        0, 1, 2: rgap = 0;
        3, 4:    rgap = 1;
        5:       rgap = 2;
        6:       rgap = 3 + ($urandom % 4);
        default: rgap = 0 + ($urandom % 3);
      endcase
    end
  endfunction
  function automatic integer rhold(input integer dummy);
    integer r;
    begin
      r = $urandom % 10;
      if (r < 6) rhold = 35 + ($urandom % 4);          // normal: result appears, held for a few cycles
      else if (r < 7) rhold = 35 + ($urandom % 40);
      else if (r < 8) rhold = 34;
      else rhold = 1 + ($urandom % 40);
    end
  endfunction

  initial begin
    // initial reset (held over 3 edges)
    rst = 1; start_i = 0; annul_i = 0; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0;
    @(posedge clk); #1; @(posedge clk); #1;
    chk_en = 1;
    @(posedge clk); #1;
    prev_rst = 1;
    cyc(0, 0, 0, 0, 0, 1'b0);
    cyc(5, 3, 0, 0, 0, 1'b0);
    cyc(5, 3, 0, 0, 1, 1'b0);
    cyc(5, 3, 1, 0, 0, 1'b0);

    // ---- a few basic operations, start held for ever so the result stays visible
    div_txn(32'd100, 32'd7, 1'b0, 60, 0, 0, 0, 3);
    div_txn(32'd100, 32'd7, 1'b1, 36, 0, 0, 0, 2);
    div_txn(-32'sd100, 32'd7, 1'b1, 37, 0, 0, 0, 2);
    div_txn(32'd100, -32'sd7, 1'b1, 35, 0, 0, 0, 2);
    div_txn(-32'sd100, -32'sd7, 1'b1, 38, 0, 0, 0, 2);
    div_txn(-32'sd100, -32'sd7, 1'b0, 38, 0, 0, 0, 2);
    div_txn(32'd0, 32'd5, 1'b1, 40, 0, 0, 0, 1);
    div_txn(32'd5, 32'd0, 1'b1, 20, 0, 0, 0, 1);

    // ---- start_i dropped at every possible cycle (non-zero divisor, unsigned and signed)
    for (k = 1; k <= 60; k = k + 1) begin
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, k, 0, 0, 1, k % 3);
      div_txn(32'd1000 + k, 32'd13, 1'b0, k, 0, 0, 0, 0);
      div_txn(-(32'd1000 + k), 32'd13, 1'b1, k, 0, 0, 0, 1);
    end
    // ---- zero divisor, every start_i hold length
    for (k = 1; k <= 12; k = k + 1) begin
      div_txn(rnd_op($urandom), 32'd0, $urandom, k, 0, 0, 0, k % 3);
      div_txn(32'hFFFFFFFF, 32'd0, 1'b1, k, 0, 0, 0, 0);
      div_txn(32'd0, 32'd0, 1'b0, k, 0, 0, 0, 1);
    end

    // ---- directed operand cross product (both signedness), start held a bit beyond the result edge
    for (i = 0; i < 16; i = i + 1)
      for (j = 0; j < 16; j = j + 1) begin
        div_txn(pick(i), pick(j), 1'b0, 35 + ((i + j) % 3), 0, 0, 0, (i + j) % 3);
        div_txn(pick(i), pick(j), 1'b1, 35 + ((i * j) % 3), 0, 0, 0, (i * j) % 4);
      end

    // ---- every combination of signs at E0 and at E33 (the E33 values decide the signs)
    for (i = 0; i < 8; i = i + 1)
      for (j = 0; j < 8; j = j + 1)
        for (k = 0; k < 3; k = k + 1) begin : signcomb
          reg [31:0] a0, b0, a1, b1;
          a0 = rnd_op($urandom) & 32'h7FFFFFFF; b0 = (rnd_op($urandom) & 32'h7FFFFFFF) | 32'd1;
          a0[31] = i[1]; b0[31] = i[0];
          if (a0[31] && ((a0 & 32'h7FFFFFFF) == 0)) a0 = 32'h80000001;
          if (!i[2] && j[2] && b0 > 32'h80000000) b0 = 32'h80000000;
          // E33/E34 differ from E0 only in the sign-defining inputs
          a1 = {j[1], a0[30:0]}; b1 = {j[0], b0[30:0]};
          if (b1 == 32'd0) b1 = b0;
          // E0 values until E32, then the E33 values for 2 cycles (E33, E34), then random
          sign_case(a0, b0, i[2], a1, b1, j[2], 35 + k);
        end

    // ---- annul at every cycle of the calculation (single pulses, start_i falls right after / earlier),
    //      always followed by a complete operation that shows whether the unit really went idle
    for (k = 1; k <= 34; k = k + 1) begin
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, k + 1, k, 1, 0, 0);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, 36, 0, 0, 1, 1);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, k + 1, k, 1, 0, 1);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, 36, 0, 0, 1, 2);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, 1 + ($urandom % (k + 1)), k, 1 + ($urandom % 3), 0, 2);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, 35 + ($urandom % 3), 0, 0, 1, 0);
      div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, k + 1, k, 1, 0, 3);
      div_txn(32'd12345, 32'd67, 1'b0, 36, 0, 0, 0, 1);
    end

    // ---- reset at every cycle of an operation (start_i held through reset, or dropped)
    for (k = 0; k <= 45; k = k + 1) begin
      for (m = 2; m <= 4; m = m + 1) begin
        xa = rnd_op($urandom); xb = rnd_op($urandom) | 32'd1; xs = $urandom;
        rst_txn(xa, xb, xs, k, m, 0, 35 + ($urandom % 3), $urandom % 3);
        rst_txn(xa, xb, xs, k, m, 1, 1 + ($urandom % 60), $urandom % 3);
      end
      // zero divisor and reset
      rst_txn(rnd_op($urandom), 32'd0, $urandom, k % 8, 2 + (k % 2), 0, 3 + ($urandom % 3), 1);
      rst_txn(rnd_op($urandom), 32'd0, $urandom, k % 6, 2, 1, 1 + ($urandom % 5), 1);
      // reset while idle, with start_i low
      cyc($urandom, $urandom, $urandom, 1'b0, 1'b0, 1'b1);
      cyc($urandom, $urandom, $urandom, 1'b0, $urandom, 1'b1);
      cyc($urandom, $urandom, $urandom, 1'b0, $urandom, (k % 2));
      cyc($urandom, $urandom, $urandom, 1'b0, 1'b0, 1'b0);
    end

    // ---- random operations
    for (n = 0; n < 3000; n = n + 1) begin
      xa = rnd_op($urandom); xb = rnd_op($urandom); xs = $urandom;
      if (($urandom % 12) == 0) xb = 32'd0;
      if (($urandom % 25) == 0) xb = xa;
      if (($urandom % 25) == 0) begin xb = rnd_op($urandom); xa = xb * ($urandom % 70000); end
      case ($urandom % 10)
        0: div_txn(xa, xb | 32'd1, xs, 1 + ($urandom % 36), 1 + ($urandom % 34), 1 + ($urandom % 2), 0, rgap(0));   // annul
        1: begin
             rst_txn(xa, xb, xs, $urandom % 46, 2 + ($urandom % 3), $urandom % 2, rhold(0), rgap(0));
           end
        default: div_txn(xa, xb, xs, rhold(0), 0, 0, $urandom, rgap(0));
      endcase
      // an annul run is followed by a complete operation so a still-busy unit is exposed
      if (n % 10 == 0) div_txn(rnd_op($urandom), rnd_op($urandom) | 32'd1, $urandom, 36 + ($urandom % 3), 0, 0, 1, 1);
    end
    // quotient/remainder near-misses: dividend = k*divisor +- 1
    for (n = 0; n < 300; n = n + 1) begin
      xb = rnd_op($urandom) | 32'd1; if ($urandom & 1) xb = xb >> ($urandom % 32); if (xb == 0) xb = 1;
      xa = xb * ($urandom % 5000) + (($urandom % 3) - 1);
      div_txn(xa, xb, $urandom, 35, 0, 0, 0, 1);
    end
    // back-to-back with a single low start_i cycle in between
    for (n = 0; n < 40; n = n + 1)
      div_txn(rnd_op($urandom), rnd_op($urandom), $urandom, 35, 0, 0, 1, 0);
    // idle for a while with annul noise, then finish
    for (n = 0; n < 10; n = n + 1) cyc($urandom, $urandom, $urandom, 1'b0, $urandom, 1'b0);
    cyc(0, 0, 0, 0, 0, 0);
    $finish;
  end

  // operation whose E0 and E33/E34 inputs are given explicitly (E1..E32 = E0 values, E35.. random)
  task automatic sign_case(input [31:0] a0, input [31:0] b0, input s0,
                           input [31:0] a1, input [31:0] b1, input s1, input integer hold);
    integer t;
    begin
      for (t = 0; t <= hold; t = t + 1) begin
        if (t <= 32)                cyc(a0, b0, s0, 1'b1, 1'b0, 1'b0);
        else if (t == 33 || t == 34) cyc(a1, b1, s1, (t < hold), 1'b0, 1'b0);
        else                        cyc($urandom, $urandom, $urandom, (t < hold), 1'b0, 1'b0);
      end
      cyc($urandom, $urandom, $urandom, 1'b0, 1'b0, 1'b0);
    end
  endtask
endmodule
