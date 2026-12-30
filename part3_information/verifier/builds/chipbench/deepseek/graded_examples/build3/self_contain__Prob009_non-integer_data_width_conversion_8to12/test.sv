`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, valid_in;
  reg [7:0] data_in;
  wire ref_valid, dut_valid;
  wire [11:0] ref_data, dut_data;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
              .valid_out(ref_valid), .data_out(ref_data));
  TopModule d(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
              .valid_out(dut_valid), .data_out(dut_data));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_valid, ref_data} !== {dut_valid, dut_data}) begin
          if (errors < 10) $display("MISMATCH at %0t: vi=%b din=%h ref=%b/%h dut=%b/%h",
            $time, valid_in, data_in, ref_valid, ref_data, dut_valid, dut_data);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end
  always @(negedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; valid_in = 0; data_in = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 9; i = i + 1) begin
      @(posedge clk); valid_in <= 1; data_in <= 8'h11 * (i + 1);
    end
    for (i = 0; i < 40; i = i + 1) begin
      @(posedge clk); valid_in <= (i % 5 != 2); data_in <= $urandom;
    end
    for (i = 0; i < 100; i = i + 1) begin
      @(posedge clk); valid_in <= 1; data_in <= $urandom;
    end
    @(posedge clk); valid_in <= 0;
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
