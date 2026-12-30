`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg data = 1'b0;
  wire match_r, match_d;
  wire not_match_r, not_match_d;

  task sendbits(input [5:0] v, input integer n);
    integer j;
    begin for (j = n - 1; j >= 0; j = j - 1) begin data = v[j]; cyc; end end
  endtask

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .data(data), .match(match_r), .not_match(not_match_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data(data), .match(match_d), .not_match(not_match_d));
  wire [1:0] rv = {match_r, not_match_r};
  wire [1:0] dv = {match_d, not_match_d};
  wire [1:0] cmask = {2{1'b1}};
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [1:0] rm, dm;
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

    integer i, r, k;
    reg [5:0] g;
    ncyc(3); rst_n = 1; ncyc(1);
    sendbits(6'b011100, 6); ncyc(1);
    sendbits(6'b011100, 6); sendbits(6'b011100, 6); sendbits(6'b011101, 6); sendbits(6'b111100, 6); sendbits(6'b011000, 6); sendbits(6'b000000, 6);
    sendbits(6'b011100, 6); sendbits(6'b101110, 6); sendbits(6'b011100, 6); sendbits(6'b001110, 6); sendbits(6'b011100, 6);
    sendbits(6'b111111, 6); sendbits(6'b010100, 6); sendbits(6'b011110, 6); sendbits(6'b001100, 6); sendbits(6'b011100, 6); ncyc(2);
    // single bit errors in each position of a group
    for (k = 0; k < 6; k = k + 1) begin sendbits(6'b011100 ^ (6'd1 << k), 6); sendbits(6'b011100, 6); end
    ncyc(3);
    for (i = 0; i < 4000; i = i + 1) begin
      r = $urandom % 16;
      g = 6'b011100;
      if (r < 6) begin end
      else if (r < 11) g = g ^ (6'd1 << ($urandom % 6));
      else if (r < 13) g = $urandom;
      else if (r == 13) begin sendbits(g, 1 + $urandom % 5); rst_n = 0; cyc; rst_n = 1; g = 6'b011100; end
      else if (r == 14) begin sendbits(g, 1 + $urandom % 5); rst_n = 0; #2; rst_n = 1; #1; g = 6'b011100; end
      else begin sendbits(g, 6); rst_n = 0; #2; rst_n = 1; #1; end    // reset right after the result cycle begins
      sendbits(g, 6);
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
