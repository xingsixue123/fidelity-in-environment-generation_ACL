`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, data;
  wire ref_flag, dut_flag;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst(rst), .data(data), .flag(ref_flag));
  TopModule d(.clk(clk), .rst(rst), .data(data), .flag(dut_flag));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if (ref_flag !== dut_flag) begin
          if (errors < 10) $display("MISMATCH at %0t: data=%b ref=%b dut=%b", $time, data, ref_flag, dut_flag);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end
  always @(negedge clk) begin #1; chk; end

  initial begin
    rst = 0; data = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 10; i = i + 1) begin @(posedge clk); data <= 1'b1; end
    for (i = 0; i < 10; i = i + 1) begin @(posedge clk); data <= 1'b0; end
    for (i = 0; i < 600; i = i + 1) begin @(posedge clk); data <= $urandom; end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
