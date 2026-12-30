`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, set;
  reg [3:0] set_num;
  wire ref_zero, dut_zero;
  wire [3:0] ref_number, dut_number;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num),
              .zero(ref_zero), .number(ref_number));
  TopModule d(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num),
              .zero(dut_zero), .number(dut_number));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_zero !== dut_zero || ref_number !== dut_number) begin
          if (errors < 10) $display("MISMATCH at %0t: set=%b sn=%h ref=%b/%h dut=%b/%h",
                                    $time, set, set_num, ref_zero, ref_number, dut_zero, dut_number);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; set = 0; set_num = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 20; i = i + 1) begin @(posedge clk); set <= 0; end
    for (i = 0; i < 40; i = i + 1) begin
      @(posedge clk);
      set <= (i % 7 == 0);
      if (i % 11 == 0) set_num <= 4'd0;
      else if (i % 13 == 0) set_num <= 4'd15;
      else set_num <= $urandom;
    end
    @(posedge clk); set <= 2'b0;
    for (i = 0; i < 30; i = i + 1) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
