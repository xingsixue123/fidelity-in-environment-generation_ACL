`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b0;
  reg data = 1'b0;
  wire flag_r, flag_d;

  task sendbits(input [7:0] v, input integer n);
    integer j;
    begin for (j = n - 1; j >= 0; j = j - 1) begin data = v[j]; cyc; end end
  endtask

  RefModule ref0 (.clk(clk), .rst(rst), .data(data), .flag(flag_r));
  TopModule dut (.clk(clk), .rst(rst), .data(data), .flag(flag_d));
  wire [0:0] rv = {flag_r};
  wire [0:0] dv = {flag_d};
  reg rseen = 1'b0;
  always @(posedge clk) rseen <= (rst == 1'b0);
  wire rst_pend = (rst == 1'b0) && !rseen;
  wire [0:0] cmask = rst_pend ? 1'b0 : ({1{1'b1}});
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
    ncyc(3); rst = 1; ncyc(1);
    sendbits(8'b1011, 4); ncyc(4);
    sendbits(8'b10110111, 8); ncyc(4);                // two overlapping matches
    sendbits(8'b1011011, 7); sendbits(8'b0, 3); ncyc(2);
    sendbits(8'b1011_1011, 8); sendbits(8'b10101011, 8); ncyc(3);
    sendbits(8'b1010_1101, 8); sendbits(8'b0111_1011, 8); sendbits(8'b0011_0110, 8); ncyc(3);
    for (i = 0; i < 6000; i = i + 1) begin
      r = $urandom % 12;
      if (r < 3) sendbits(8'b1011, 4);
      else if (r == 3) sendbits(8'b10110, 5);
      else if (r == 4) sendbits(8'b1011 ^ (8'd1 << ($urandom % 4)), 4);
      else if (r == 5) begin sendbits(8'b1011, 1 + $urandom % 4); rst = 0; ncyc(1 + $urandom % 2); rst = 1; end
      else if (r == 6) begin sendbits(8'b1011, 4); rst = 0; cyc; rst = 1; end
      else begin data = $urandom; cyc; end
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
