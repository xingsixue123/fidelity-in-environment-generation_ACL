`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, mode;
  wire ref_zero, dut_zero;
  wire [3:0] ref_number, dut_number;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .mode(mode), .number(ref_number), .zero(ref_zero));
  TopModule d(.clk(clk), .rst_n(rst_n), .mode(mode), .number(dut_number), .zero(dut_zero));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_zero !== dut_zero || ref_number !== dut_number) begin
          if (errors < 10) $display("MISMATCH at %0t: mode=%b ref=%b/%h dut=%b/%h",
                                    $time, mode, ref_zero, ref_number, dut_zero, dut_number);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; mode = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 12; i = i + 1) begin @(posedge clk); mode <= 1; end
    for (i = 0; i < 12; i = i + 1) begin @(posedge clk); mode <= 0; end
    for (i = 0; i < 100; i = i + 1) begin @(posedge clk); mode <= $urandom; end
    for (i = 0; i < 20; i = i + 1) begin @(posedge clk); mode <= 0; end
    for (i = 0; i < 20; i = i + 1) begin @(posedge clk); mode <= 1; end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
