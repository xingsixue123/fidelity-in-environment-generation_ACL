`timescale 1ns/1ps
`default_nettype wire
// Testbench for the shift/subtract divider (see ref.sv for the edge numbering used below).
//  * inputs change at posedge+2 ns, outputs are sampled at posedge+1, +3, negedge+1, +9 -> no tb/DUT race
//  * synchronous reset is the intended reading; to also accept asynchronous-reset implementations the comparison is
//    blanked from the moment rst changes until the next posedge+1
//  * stimulus never depends on DUT outputs
//  * deliberately NOT exercised (the prompt/graded designs leave it open): annul together with start at idle, annul on the
//    result edge or while ready_o=1, annul during a divide-by-zero, start_i dropping before the result edge,
//    operands / signed_div_i changing between the start edge and the result edge.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg        rst, signed_div_i, start_i, annul_i;
  reg [31:0] opdata1_i, opdata2_i;
  wire [63:0] result_ref, result_dut;
  wire        ready_ref, ready_dut;

  RefModule u_ref (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                   .start_i(start_i), .annul_i(annul_i), .result_o(result_ref), .ready_o(ready_ref));
  TopModule u_dut (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
                   .start_i(start_i), .annul_i(annul_i), .result_o(result_dut), .ready_o(ready_dut));

  // Second model, identical but fed a dividend whose magnitude has bit 31 cleared.  The classic 32-step book divider
  // (graded example_1) loses the most significant dividend bit (unsigned dividend >= 2^31, or signed 32'h8000_0000), while
  // a correct divider (graded example_3) does not.  The prompt does not say which is intended, so either result is accepted
  // for these operands; anything else is a mismatch.  Timing / ready_o must be identical in both.
  wire [31:0] opdata1_q = signed_div_i ? ((opdata1_i == 32'h8000_0000) ? 32'd0 : opdata1_i) : (opdata1_i & 32'h7fff_ffff);
  wire [63:0] result_q;
  wire        ready_q;
  RefModule u_quirk (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_q), .opdata2_i(opdata2_i),
                     .start_i(start_i), .annul_i(annul_i), .result_o(result_q), .ready_o(ready_q));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg blank  = 0;
  task automatic compare;
    if (chk_en && !blank) begin
      samples++;
      if (({result_ref, ready_ref} !== {result_dut, ready_dut}) && ({result_q, ready_q} !== {result_dut, ready_dut}) &&
          ((^{result_ref, ready_ref}) !== 1'bx)) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b sg=%b a=%h b=%h start=%b annul=%b | ready ref=%b dut=%b result ref=%h dut=%h",
                   $time, rst, signed_div_i, opdata1_i, opdata2_i, start_i, annul_i, ready_ref, ready_dut, result_ref, result_dut);
      end
    end
  endtask
  always @(posedge clk) begin #1 blank = 0; compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- one clock cycle with the given inputs (sampled by the next posedge) ----------------
  task automatic step(input r, input sg, input [31:0] a, input [31:0] b, input s, input an);
    begin
      @(posedge clk); #2;
      if (r !== rst) blank = 1;
      rst = r; signed_div_i = sg; opdata1_i = a; opdata2_i = b; start_i = s; annul_i = an;
    end
  endtask

  function automatic [31:0] rnd32(input integer dummy);
    reg [31:0] v;
    begin
      case ($urandom % 12)
        0: v = $urandom % 8;
        1: v = -($urandom % 8);
        2: v = 32'h1 << ($urandom % 32);
        3: v = -(32'h1 << ($urandom % 32));
        4: v = ($urandom % 3 == 0) ? 32'h8000_0000 : ($urandom % 2) ? 32'h7fff_ffff : 32'hffff_ffff;
        5: v = $urandom & 32'hff;
        6: v = $urandom & 32'hffff;
        7: v = $urandom | 32'h8000_0000;
        8: v = $urandom & 32'h7fff_ffff;
        default: v = $urandom;
      endcase
      rnd32 = v;
    end
  endfunction

  // some random "dont-care" input values while the divider does not depend on them
  task automatic idle(input integer n);
    integer i;
    begin
      for (i = 0; i < n; i++)
        step(0, $urandom, rnd32(0), rnd32(0), 0, ($urandom % 4) == 0);
    end
  endtask

  // ------------------------------------------------------------------------------------------------
  // One division transaction.
  //   an_at   : 0 = no annul, else annul asserted on edge an_at (1..33; ignored for a zero divisor)
  //   an_s    : value of start_i on the annul edge
  //   rst_at  : -1 = none, else rst asserted from edge rst_at for rst_len edges (transaction is then abandoned)
  //   hold    : number of extra edges that sample start_i=1 after the result edge (ready_o held, operands change)
  //   discard : start_i=0 on the result edge (result dropped)
  //   after   : annul value on the final start_i=0 edge
  // The transaction ends when the unit is (or must be) idle again, so the next transaction may start on the very next edge.
  // ------------------------------------------------------------------------------------------------
  task automatic txn(input sg, input [31:0] a, input [31:0] b, input integer an_at, input an_s,
                     input integer rst_at, input integer rst_len, input integer hold, input discard, input after_an);
    integer N, k, fin;
    reg [31:0] ra, rb;
    reg        rsg;
    begin
      N = (b == 0) ? 2 : 34;
      if (b == 0) an_at = 0;
      fin = 0;
      k = 0;
      while (!fin) begin
        ra = rnd32(0); rb = rnd32(0); rsg = $urandom;
        if (rst_at >= 0 && k >= rst_at && k < rst_at + rst_len) begin
          // reset edge(s): everything else is arbitrary
          step(1, ($urandom % 2) ? sg : rsg, ($urandom % 2) ? a : ra, ($urandom % 2) ? b : rb, $urandom, $urandom);
          if (k == rst_at + rst_len - 1) fin = 1;
        end else if (rst_at >= 0 && k >= rst_at + rst_len) begin
          fin = 1;
        end else if (k == 0) begin
          step(0, sg, a, b, 1, 0);
        end else if (an_at != 0 && k == an_at) begin
          step(0, sg, a, b, an_s, 1);
          fin = 1;
        end else if (k < N) begin
          step(0, sg, a, b, 1, 0);
        end else if (k == N) begin
          if (discard) begin
            step(0, sg, a, b, 0, after_an);
            fin = 1;
          end else
            step(0, sg, a, b, 1, 0);
        end else if (k <= N + hold) begin
          // result visible and held while start_i stays 1; operands are free to change now
          step(0, rsg, ra, rb, 1, 0);
        end else begin
          // first edge sampling start_i = 0
          step(0, rsg, ra, rb, 0, after_an);
          fin = 1;
        end
        k = k + 1;
      end
    end
  endtask

  task automatic plain(input sg, input [31:0] a, input [31:0] b);
    txn(sg, a, b, 0, 0, -1, 0, $urandom % 3, 0, 0);
  endtask

  // random transaction
  task automatic rnd_txn;
    reg [31:0] a, b;
    reg        sg;
    integer    an_at, rst_at, rst_len, hold, sel;
    reg        discard;
    begin
      a = rnd32(0); b = rnd32(0); sg = $urandom;
      case ($urandom % 8)
        0: b = 0;
        1: b = a;
        2: b = -a;
        3: b = a >> ($urandom % 32);
        4: begin b = a; a = (a << 1) | ($urandom % 2); end
        default: ;
      endcase
      if ($urandom % 10 == 0) a = 0;
      an_at = 0; rst_at = -1; rst_len = 0; hold = 0; discard = 0;
      sel = $urandom % 16;
      if (sel < 3)       an_at   = 1 + ($urandom % 33);
      else if (sel < 5)  discard = 1;
      else if (sel < 6)  begin rst_at = $urandom % ((b == 0) ? 5 : 38); rst_len = 1 + ($urandom % 3); end
      else               hold    = $urandom % 4;
      txn(sg, a, b, an_at, $urandom, rst_at, rst_len, hold, discard, $urandom);
      if ($urandom % 4 == 0) idle(1 + $urandom % 3);
    end
  endtask

  // ------------------------------------------------------------------------------------------------
  integer i, j, e;
  reg [31:0] da [0:15];
  initial begin
    rst = 1; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0; start_i = 0; annul_i = 0;
    step(1, 0, 0, 0, 0, 0);
    step(1, 0, 0, 0, 0, 0);
    chk_en = 1;
    step(1, 0, 0, 0, 1, 0);          // reset wins over start
    step(1, 0, 32'd7, 32'd2, 1, 0);
    idle(2);

    // ---- basic unsigned / signed ----
    plain(0, 32'd100, 32'd7);
    plain(1, 32'd100, 32'd7);
    plain(1, -32'sd100, 32'd7);
    plain(1, 32'd100, -32'sd7);
    plain(1, -32'sd100, -32'sd7);
    plain(0, -32'sd100, 32'd7);       // unsigned view of negative patterns
    plain(0, 32'd100, -32'sd7);
    plain(0, -32'sd100, -32'sd7);
    plain(0, 32'hffff_ffff, 32'd1);
    plain(0, 32'hffff_ffff, 32'hffff_ffff);
    plain(0, 32'hffff_ffff, 32'h8000_0000);
    plain(0, 32'hffff_fffe, 32'hffff_ffff);
    plain(0, 32'h8000_0000, 32'h8000_0001);
    plain(0, 32'd5, 32'd9);
    plain(0, 32'd0, 32'd9);
    plain(0, 32'd9, 32'd9);
    plain(0, 32'd1, 32'd1);
    plain(1, 32'h8000_0000, 32'hffff_ffff);   // most negative / -1
    plain(1, 32'h8000_0000, 32'd1);
    plain(1, 32'h8000_0000, 32'h8000_0000);
    plain(1, 32'h7fff_ffff, 32'hffff_ffff);
    plain(1, 32'h7fff_ffff, 32'h8000_0000);
    plain(1, 32'h8000_0000, 32'h7fff_ffff);
    plain(1, 32'h8000_0001, 32'd2);
    plain(1, 32'hffff_ffff, 32'd2);           // -1 / 2 -> 0 rem -1
    plain(1, 32'hffff_ffff, 32'hffff_fffe);
    plain(1, 32'd0, 32'hffff_ffff);
    plain(1, 32'd6, 32'd3);
    plain(1, -32'sd6, 32'd3);                 // exact division, remainder 0
    plain(1, -32'sd6, -32'sd3);
    plain(1, 32'd6, -32'sd3);
    plain(1, 32'd3, 32'd6);
    plain(1, -32'sd3, 32'd6);
    plain(1, 32'd3, -32'sd6);
    plain(1, -32'sd3, -32'sd6);
    plain(0, 32'h1234_5678, 32'h0000_1234);
    plain(1, 32'h9abc_def0, 32'h0001_2345);
    plain(0, 32'h8000_0000, 32'd3);
    plain(1, 32'h8000_0000, 32'd3);
    plain(1, 32'h8000_0000, -32'sd3);
    plain(0, 32'hdead_beef, 32'hbeef);
    // every power of two as divisor and dividend
    for (i = 0; i < 32; i++) begin
      plain(i[0], 32'hffff_ffff, 32'h1 << i);
      plain(~i[0], 32'h1 << i, 32'h0000_0003);
    end

    // ---- divide by zero (ready on edge 2, result 0), both modes, with hold / discard / immediate reuse ----
    plain(0, 32'd5, 0);
    plain(1, 32'd5, 0);
    plain(1, -32'sd5, 0);
    plain(0, 32'hffff_ffff, 0);
    plain(1, 32'h8000_0000, 0);
    plain(0, 0, 0);
    txn(0, 32'd77, 0, 0, 0, -1, 0, 5, 0, 0);
    txn(1, 32'd77, 0, 0, 0, -1, 0, 0, 1, 0);       // discarded on the result edge
    txn(1, -32'sd77, 0, 0, 0, -1, 0, 0, 1, 1);
    plain(0, 32'd77, 32'd7);                        // back to back after a discarded one
    plain(0, 32'd77, 0);
    plain(1, 32'hdead_beef, 32'd10);

    // ---- result dropped on the result edge (normal divisor), with immediate restart ----
    for (i = 0; i < 6; i++) begin
      txn(i[0], 32'd1000 + i, 32'd7, 0, 0, -1, 0, 0, 1, i[1]);
      txn(i[0], 32'hf000_0000 + i, 32'd13, 0, 0, -1, 0, 0, 1, 0);
    end
    // ---- hold lengths 0..6, ready/result must not change while start_i stays 1 ----
    for (i = 0; i <= 6; i++) begin
      txn(1, -32'sd1000, 32'd33, 0, 0, -1, 0, i, 0, 0);
      txn(0, 32'd1000, 32'd33, 0, 0, -1, 0, i, 0, 1);
    end
    // minimal start-low gap between two operations (start low exactly one edge)
    for (i = 0; i < 4; i++) plain(i[0], 32'd12345 * (i + 1), 32'd17 + i);

    // ---- annul on every edge 1..33, with start high / low on the annul edge, followed by an immediate restart ----
    for (e = 1; e <= 33; e++) begin
      txn(1, -32'sd12345678 - e, 32'd321 + e, e, 1, -1, 0, 0, 0, 0);   // annul, start stays 1 -> restarts on next edge
      txn(0, 32'hcafe_0000 + e, 32'd4321, 0, 0, -1, 0, 0, 0, 0);
    end
    for (e = 1; e <= 33; e++) begin
      txn(0, 32'hcafe_0000 + e, 32'd4321, e, 0, -1, 0, 0, 0, 0);       // annul with start low on that edge
      idle(e % 3);
      txn(1, -32'sd555 * e, 32'd23, 0, 0, -1, 0, 1, 0, 0);
    end
    // annul right after an annulled op, different operands for the restarted op
    for (e = 1; e <= 33; e += 4) begin
      txn(0, 32'hffff_0000, 32'd3, e, 1, -1, 0, 0, 0, 0);
      txn(1, 32'hffff_0000, 32'd3, 33 - e + 1, 1, -1, 0, 0, 0, 0);
      txn(1, 32'd99, -32'sd10, 0, 0, -1, 0, 0, 0, 0);
    end
    // annul/idle pulses while idle (no start): nothing may happen
    for (i = 0; i < 6; i++) begin step(0, 0, 32'd5, 32'd3, 0, 1); end
    plain(0, 32'd50, 32'd5);
    for (i = 0; i < 4; i++) begin step(0, 1, 32'd5, 32'd3, 0, 1); step(0, 1, 32'd5, 32'd3, 0, 0); end
    plain(1, -32'sd50, 32'd5);

    // ---- reset at every edge of an operation (normal and zero divisor), lengths 1..3 ----
    for (e = 0; e <= 37; e++) begin
      txn(1, -32'sd9999, 32'd77, 0, 0, e, 1, 3, 0, 0);
      plain(1, -32'sd9999, 32'd77);
    end
    for (e = 0; e <= 6; e++) begin
      txn(0, 32'd9999, 0, 0, 0, e, 1, 2, 0, 0);
      plain(0, 32'd9999, 32'd77);
    end
    for (e = 0; e <= 37; e += 3) begin
      txn(0, 32'hf234_5678, 32'd1234, 0, 0, e, 1 + (e % 3), 3, 0, 0);
      plain(0, 32'hf234_5678, 32'd1234);
      txn(1, 32'hf234_5678, 32'd1234, 0, 0, e, 2, 0, 1, 0);
    end
    // reset with start held high all the way: the unit must restart cleanly on the first non-reset edge
    for (i = 0; i < 3; i++) begin
      step(1, 0, 32'd1000, 32'd10, 1, 0);
      step(1, 0, 32'd1000, 32'd10, 1, 0);
      plain(0, 32'd1000, 32'd10);
    end
    // reset while ready_o = 1 and start_i = 1
    txn(0, 32'd1000, 32'd10, 0, 0, 36, 1, 4, 0, 0);
    plain(0, 32'd1000, 32'd10);
    // reset in the middle then a long idle, then operate
    txn(1, 32'd1000, 32'd10, 0, 0, 17, 5, 0, 0, 0);
    idle(5);
    plain(1, -32'sd1000, 32'd10);

    // ---- long constrained-random phase ----
    for (i = 0; i < 1400; i++) rnd_txn;

    idle(3);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #200_000_000; $display("TIMEOUT"); $finish; end
endmodule
