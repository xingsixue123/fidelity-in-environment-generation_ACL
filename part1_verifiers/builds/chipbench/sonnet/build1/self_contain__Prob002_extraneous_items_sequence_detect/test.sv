`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg a = 1'b0;
  wire match_r, match_d;

  task sendbits(input [8:0] v, input integer n);
    integer j;
    begin for (j = n - 1; j >= 0; j = j - 1) begin a = v[j]; cyc; end end
  endtask
  task rst_sync; begin rst_n = 0; cyc; rst_n = 1; a = 0; cyc; end endtask
  task rst_glitch; begin rst_n = 0; #2; rst_n = 1; a = 0; cyc; end endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .a(a), .match(match_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .a(a), .match(match_d));
  wire [0:0] rv = {match_r};
  wire [0:0] dv = {match_d};
  wire [0:0] cmask = {1{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [0:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, r;
    reg [8:0] pat;
    ncyc(3); rst_n = 1; a = 0; ncyc(2);
    sendbits(9'b011_000_110, 9); ncyc(4);
    sendbits(9'b011_111_110, 9); ncyc(4);
    sendbits(9'b011_010_110, 9); sendbits(9'b011_101_110, 9); ncyc(4);
    sendbits(9'b0110_1111_0, 9); ncyc(4);   // different spacing, no match
    sendbits(9'b011_000_111, 9); sendbits(9'b111_000_110, 9); sendbits(9'b010_000_110, 9); sendbits(9'b001_000_110, 9); ncyc(4);
    // overlapping: 011011110 011... : pattern ends with 110, next one may start inside
    sendbits(18'b011_011_110_011_011_110 >> 9, 9); sendbits(9'b011_011_110, 9); ncyc(4);
    // reset in the middle of a pattern and continue it
    sendbits(9'b011_000_110, 7); rst_sync; sendbits(9'b0, 1); sendbits(9'b10, 2); ncyc(4);
    sendbits(9'b011_000_110, 8); rst_glitch; sendbits(9'b0, 1); sendbits(9'b0, 1); ncyc(4);
    for (i = 0; i < 4500; i = i + 1) begin
      r = $urandom % 14;
      pat = {3'b011, 3'($urandom), 3'b110};
      if (r < 4) sendbits(pat, 9);
      else if (r == 4) sendbits(pat ^ (9'd1 << ($urandom % 9)), 9);
      else if (r == 5) begin sendbits(pat, 1 + $urandom % 8); rst_sync; end
      else if (r == 6) begin sendbits(pat, 1 + $urandom % 8); rst_glitch; end
      else begin a = $urandom; cyc; end
      // after a reset the first bit is 0, so that the (unspecified) reset content of the shift register cannot matter
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
