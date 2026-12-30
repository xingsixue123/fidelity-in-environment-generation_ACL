`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial forever #5 clk = ~clk;           // posedges at 5,15,..  negedges at 10,20,..

  reg         rst, signed_div_i, start_i, annul_i;
  reg  [31:0] opdata1_i, opdata2_i;
  wire [63:0] result_ref, result_dut;
  wire        ready_ref, ready_dut;

  RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                   .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                   .result_o(result_ref), .ready_o(ready_ref));
  TopModule dut_i (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
                   .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
                   .result_o(result_dut), .ready_o(ready_dut));

  // reference X (and only reference X) is "don't care" per bit: wildcard match with the reference as
  // right-hand operand (same result as a per-bit loop, but fast enough for ~10^5 samples)
  function automatic bit eqx(input [255:0] r, input [255:0] d);
    eqx = ((d ==? r) === 1'b1);
  endfunction

  integer errors = 0, samples = 0;
  // sample 1 ns before every clock edge (t = 4, 9, 14, ...)
  initial begin
    #4;
    forever begin
      samples = samples + 1;
      if (!eqx({191'b0, result_ref, ready_ref}, {191'b0, result_dut, ready_dut})) errors = errors + 1;
      #5;
    end
  end

  // ---------------------------------------------------------------- stimulus helpers
  // one clock edge: drive the inputs (they are sampled by the next posedge), wait for it, then 2 ns
  task automatic step(input s, input an, input sg, input [31:0] a, input [31:0] b);
    begin
      start_i = s; annul_i = an; signed_div_i = sg; opdata1_i = a; opdata2_i = b;
      @(posedge clk); #2;
    end
  endtask

  // random operand with a bias towards corner values
  function automatic [31:0] rnd_op(input integer dummy);
    integer r;
    begin
      r = $urandom % 20;
      case (r)
        0:  rnd_op = 32'h0000_0000;
        1:  rnd_op = 32'h0000_0001;
        2:  rnd_op = 32'hFFFF_FFFF;
        3:  rnd_op = 32'h8000_0000;
        4:  rnd_op = 32'h7FFF_FFFF;
        5:  rnd_op = 32'h0000_0002;
        6:  rnd_op = 32'hFFFF_FFFE;
        7:  rnd_op = 32'h8000_0001;
        8, 9, 10: rnd_op = $urandom >> ($urandom % 32);
        11, 12:   rnd_op = ~($urandom >> ($urandom % 32)) + 32'd1;
        default:  rnd_op = $urandom;
      endcase
    end
  endfunction

  // random operand pair with divisor > dividend, equal, neighbours, negations ...
  task automatic pick(output [31:0] a, output [31:0] b);
    integer m;
    begin
      m = $urandom % 16;
      a = rnd_op(0);
      b = rnd_op(0);
      case (m)
        0:  b = a;
        1:  b = a + 32'd1;
        2:  b = a - 32'd1;
        3:  b = ~a + 32'd1;
        4:  b = ($urandom % 3 == 0) ? 32'd0 : b;
        5:  begin a = $urandom >> ($urandom % 32); b = $urandom | 32'd1; end
        6:  begin a = $urandom | 32'h8000_0000; b = $urandom >> ($urandom % 32); end
        default: ;
      endcase
    end
  endtask

  // One complete division scenario.  Edge 0 is the edge that samples start_i = 1 while idle; the
  // scenario ends on the edge after which the unit is certainly idle again, followed by 'gap' idle edges.
  //   annul_at : 0 = none, else edge 1..33 (non-zero divisor only) at which annul_i = 1 (single pulse)
  //   drop_at  : 0 = none, else edge (before the result edge) at which start_i = 0 (ignored by the unit)
  //   p_drop   : % chance per edge of start_i = 0 before the result edge
  //   p_chg    : % chance per edge of new random operands / signed_div_i
  //   chg33    : 0 none, 1..7 xor mask on {signed_div_i, op1[31], op2[31]} at the edge before the result
  //              edge (the sign fix-up edge), 8 = new random operands
  //   discard  : start_i = 0 on the result edge
  //   hold     : edges with start_i = 1 after the result edge before start_i drops
  task automatic scen(input sg0, input [31:0] a0, input [31:0] b0,
                      input integer annul_at, input integer drop_at, input integer p_drop,
                      input integer p_chg, input integer chg33, input integer discard,
                      input integer hold, input integer gap);
    integer L, e, i;
    reg s, an, sg, done;
    reg [31:0] a, b;
    begin
      L = (b0 == 32'd0) ? 2 : 34;
      done = 0;
      step(1'b1, 1'b0, sg0, a0, b0);
      sg = sg0; a = a0; b = b0;
      for (e = 1; e <= L && !done; e = e + 1) begin
        s = 1'b1; an = 1'b0;
        if (($urandom % 100) < p_chg) begin sg = $urandom; a = rnd_op(0); b = rnd_op(0); end
        if (e < L) begin
          if (e == drop_at || ($urandom % 100) < p_drop) s = 1'b0;
        end else begin
          s = !discard;
        end
        if (e == L - 1) begin
          if (chg33 >= 1 && chg33 <= 7) begin
            sg = sg ^ chg33[2]; a[31] = a[31] ^ chg33[1]; b[31] = b[31] ^ chg33[0];
          end else if (chg33 == 8) begin
            sg = $urandom; a = rnd_op(0); b = rnd_op(0);
          end
          // keep clear of the one corner where the prompt's "remainder negated if op1 negative" and
          // the remainder's own top bit could disagree: signed_div_i 0 -> 1 with remainder >= 2**31
          if (L == 34 && !sg0 && sg && ((a0 % b0) >> 31)) sg = 1'b0;
        end
        if (e == annul_at && L == 34) begin an = 1'b1; done = 1; end
        step(s, an, sg, a, b);
      end
      if (!done) begin
        if (!discard) begin
          for (i = 0; i < hold; i = i + 1)
            step(1'b1, 1'b0, $urandom, (($urandom % 4) == 0) ? rnd_op(0) : a, (($urandom % 4) == 0) ? rnd_op(0) : b);
          step(1'b0, 1'b0, $urandom, rnd_op(0), rnd_op(0));
        end
      end
      for (i = 0; i < gap; i = i + 1)
        step(1'b0, 1'b0, $urandom, rnd_op(0), rnd_op(0));
    end
  endtask

  reg [31:0] corner [0:13];
  integer n, i, j, k, m, sgi;
  reg [31:0] ra, rb;
  integer r_annul, r_drop, r_pdrop, r_pchg, r_chg33, r_disc, r_hold, r_gap, r_sel;

  initial begin
    // time 0: all inputs initialised, reset asserted (reset is only applied at start-up)
    rst <= 1'b1; start_i <= 1'b0; annul_i <= 1'b0; signed_div_i <= 1'b0; opdata1_i <= 32'd0; opdata2_i <= 32'd0;
    corner[0]  = 32'h0000_0000; corner[1]  = 32'h0000_0001; corner[2]  = 32'h0000_0002; corner[3]  = 32'h0000_0003;
    corner[4]  = 32'hFFFF_FFFF; corner[5]  = 32'hFFFF_FFFE; corner[6]  = 32'h8000_0000; corner[7]  = 32'h8000_0001;
    corner[8]  = 32'h7FFF_FFFF; corner[9]  = 32'h7FFF_FFFE; corner[10] = 32'h0001_0000; corner[11] = 32'hFFFF_0000;
    corner[12] = 32'h1234_5678; corner[13] = 32'hDEAD_BEEF;
    @(posedge clk); #2;
    @(posedge clk); #2;
    @(posedge clk); #2;
    rst = 1'b0;
    @(posedge clk); #2;
    @(posedge clk); #2;

    // ---- directed: the timing of every kind of scenario
    scen(1'b0, 32'd100, 32'd7, 0, 0, 0, 0, 0, 0, 3, 2);          // plain unsigned, hold 3 edges
    scen(1'b1, -32'sd100, 32'd7, 0, 0, 0, 0, 0, 0, 0, 0);        // signed, drop right at result
    scen(1'b1, 32'd100, -32'sd7, 0, 0, 0, 0, 0, 0, 5, 1);
    scen(1'b1, -32'sd100, -32'sd7, 0, 0, 0, 0, 0, 0, 1, 0);
    scen(1'b0, 32'd100, 32'd7, 0, 0, 0, 0, 0, 1, 0, 2);          // result discarded
    scen(1'b1, -32'sd100, 32'd7, 0, 0, 0, 0, 0, 1, 0, 0);        // result discarded, immediate restart
    scen(1'b0, 32'd77, 32'd0, 0, 0, 0, 0, 0, 0, 4, 2);           // divide by zero, held
    scen(1'b1, -32'sd1000, 32'd7, 0, 0, 0, 0, 0, 0, 40, 1);       // long hold
    scen(1'b0, 32'd5, 32'd0, 0, 0, 0, 0, 0, 0, 25, 1);           // long hold, divide by zero
    scen(1'b1, -32'sd5, 32'd0, 0, 0, 0, 0, 0, 0, 0, 0);          // divide by zero, drop at result
    scen(1'b0, 32'd77, 32'd0, 0, 0, 0, 0, 0, 1, 0, 1);           // divide by zero, discarded
    scen(1'b1, 32'd0, 32'd0, 0, 1, 0, 0, 0, 0, 2, 1);            // 0/0, start_i low on edge 1
    scen(1'b0, 32'd1000, 32'd0, 0, 1, 0, 0, 0, 1, 0, 0);
    // start_i low (ignored) at every single edge of a division
    for (k = 1; k <= 33; k = k + 1)
      scen(k[0], (k[1] ? 32'd123456789 : -32'sd123456789), (k[2] ? 32'd1000 : -32'sd1000), 0, k, 0, 0, 0, 0, k % 3, k % 2);
    // start_i low for most of the division
    scen(1'b1, 32'hFFFF_FF00, 32'd13, 0, 0, 80, 0, 0, 0, 1, 1);
    scen(1'b0, 32'hFFFF_FF00, 32'd13, 0, 0, 80, 0, 0, 0, 1, 1);
    // annul at every edge 1..33 (single pulse), then immediate or delayed restart
    for (k = 1; k <= 33; k = k + 1) begin
      scen(k[0], 32'd1000 + k, 32'd3 + k, k, 0, 0, 0, 0, 0, 0, (k % 4 == 0) ? 1 : 0);
      scen(~k[0], 32'hFFFF_F000 + k, 32'd17 + k, 0, 0, 0, 0, 0, 0, k % 3, 0);
    end
    for (k = 1; k <= 33; k = k + 4) begin
      scen(k[1], 32'h8000_0000 + k, 32'd3, k, 0, 30, 20, 0, 0, 0, 2);
      scen(1'b1, 32'd9, 32'hFFFF_FFFB, 0, 0, 0, 0, 0, 1, 0, 0);
    end
    // changing signed_div_i / operand signs at the sign fix-up edge
    for (sgi = 0; sgi < 2; sgi = sgi + 1)
      for (i = 0; i < 4; i = i + 1)
        for (m = 0; m < 9; m = m + 1)
          scen(sgi[0], i[0] ? -32'sd100 : 32'd100, i[1] ? -32'sd7 : 32'd7, 0, 0, 0, 0, m, 0, m % 2, 0);
    // operands (and zero divisors) changing all the time
    for (n = 0; n < 24; n = n + 1)
      scen(n[0], 32'd5000 + n, 32'd13, 0, 0, 0, 60, 0, 0, 1, 0);

    // ---- directed: corner operand matrix, signed and unsigned
    for (sgi = 0; sgi < 2; sgi = sgi + 1)
      for (i = 0; i < 14; i = i + 1)
        for (j = 0; j < 14; j = j + 1)
          scen(sgi[0], corner[i], corner[j], 0, 0, 0, 0, 0, 0, (i + j) % 3, i % 2);

    // ---- random section
    for (n = 0; n < 700; n = n + 1) begin
      pick(ra, rb);
      r_sel   = $urandom % 100;
      r_annul = (($urandom % 100) < 20) ? ((($urandom % 3) == 0) ? (($urandom % 2) ? 1 : 33) : (1 + ($urandom % 33))) : 0;
      r_drop  = (($urandom % 100) < 25) ? (1 + ($urandom % 33)) : 0;
      r_pdrop = (r_sel < 60) ? 0 : ((r_sel < 85) ? 10 : 40);
      r_pchg  = (($urandom % 100) < 50) ? 0 : ((($urandom % 2) ? 5 : 30));
      r_chg33 = (($urandom % 100) < 30) ? 0 : ((($urandom % 100) < 70) ? (1 + ($urandom % 7)) : 8);
      r_disc  = (($urandom % 100) < 20);
      r_hold  = (($urandom % 10) == 0) ? (8 + ($urandom % 40)) : ($urandom % 5);
      r_gap   = (($urandom % 2) == 0) ? 0 : ($urandom % 4);
      scen($urandom, ra, rb, r_annul, r_drop, r_pdrop, r_pchg, r_chg33, r_disc, r_hold, r_gap);
    end

    step(1'b0, 1'b0, 1'b0, 32'd0, 32'd0);
    step(1'b0, 1'b0, 1'b0, 32'd0, 32'd0);
    #1 $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
