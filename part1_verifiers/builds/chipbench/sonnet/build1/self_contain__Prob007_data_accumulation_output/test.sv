`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst_n = 1'b0;
  reg [7:0] data_in = 8'd0;
  reg valid_a = 1'b0;
  reg ready_b = 1'b0;
  wire ready_a_r, ready_a_d;
  wire valid_b_r, valid_b_d;
  wire [9:0] data_out_r, data_out_d;

  RefModule ref0 (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_r), .valid_b(valid_b_r), .data_out(data_out_r));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b), .ready_a(ready_a_d), .valid_b(valid_b_d), .data_out(data_out_d));
  wire [11:0] rv = {ready_a_r, valid_b_r, data_out_r};
  wire [11:0] dv = {ready_a_d, valid_b_d, data_out_d};
  reg rseen = 1'b0;
  always @(posedge clk) rseen <= (rst_n == 1'b0);
  wire rst_pend = (rst_n == 1'b0) && !rseen;
  wire [11:0] cmask = rst_pend ? 12'b0 : ({12{1'b1}});
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [11:0] rm, dm;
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

    integer i, k, pv, pr, ph;
    ncyc(3); rst_n = 1; ncyc(1);
    // full speed, downstream always ready
    ready_b = 1; valid_a = 1;
    for (i = 0; i < 24; i = i + 1) begin data_in = 8'hFF - i; cyc; end
    valid_a = 0; ncyc(3);
    // downstream not ready: back-pressure
    ready_b = 0; valid_a = 1;
    for (i = 0; i < 16; i = i + 1) begin data_in = 8'hF0 + i; cyc; if (i == 9) ready_b = 1; if (i == 10) ready_b = 0; if (i == 13) ready_b = 1; end
    valid_a = 0; ready_b = 1; ncyc(3);
    for (k = 0; k < 160; k = k + 1) begin
      pv = 10 + ($urandom % 91);
      case ($urandom % 4) 0: pr = 100; 1: pr = 10 + ($urandom % 40); default: pr = 40 + ($urandom % 61); endcase
      ph = 20 + ($urandom % 100);
      for (i = 0; i < ph; i = i + 1) begin
        valid_a = (($urandom % 100) < pv); ready_b = (($urandom % 100) < pr);
        data_in = (($urandom % 4) == 0) ? 8'hFF : $urandom;
        cyc;
      end
      case ($urandom % 8)
        0: begin rst_n = 0; cyc; rst_n = 1; end
        1: begin rst_n = 0; ncyc(2); rst_n = 1; end
        default: ;
      endcase
    end
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
