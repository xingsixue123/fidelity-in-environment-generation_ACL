`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, valid_a, ready_b;
  reg [7:0] data_in;
  wire ref_ready, ref_valid, dut_ready, dut_valid;
  wire [9:0] ref_data, dut_data;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;
  reg [7:0] dv;

  RefModule r(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
              .ready_a(ref_ready), .valid_b(ref_valid), .data_out(ref_data));
  TopModule d(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
              .ready_a(dut_ready), .valid_b(dut_valid), .data_out(dut_data));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_ready, ref_valid, ref_data} !== {dut_ready, dut_valid, dut_data}) begin
          if (errors < 10) $display("MISMATCH at %0t: va=%b rb=%b din=%0d ref=%b/%b/%0d dut=%b/%b/%0d",
            $time, valid_a, ready_b, data_in, ref_ready, ref_valid, ref_data, dut_ready, dut_valid, dut_data);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; valid_a = 0; ready_b = 1; data_in = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    // Four values, first group
    dv = 8'd10;
    for (i = 0; i < 4; i = i + 1) begin
      @(posedge clk); valid_a <= 1; ready_b <= 1; data_in <= dv; dv = dv + 8'd10;
    end
    @(posedge clk); valid_a <= 0;
    // Backpressure while output valid
    for (i = 0; i < 8; i = i + 1) begin @(posedge clk); valid_a <= 0; ready_b <= 0; end
    @(posedge clk); ready_b <= 1;
    // Continuous full-rate groups
    for (i = 0; i < 40; i = i + 1) begin
      @(posedge clk); valid_a <= 1; ready_b <= 1; data_in <= i[7:0];
    end
    // Random handshakes
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk); valid_a <= $urandom; ready_b <= ($urandom % 4 != 0); data_in <= $urandom;
    end
    repeat (10) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
