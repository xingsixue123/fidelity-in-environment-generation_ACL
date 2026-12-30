`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, valid_a, data_a;
  wire ref_ready, ref_valid, dut_ready, dut_valid;
  wire [5:0] ref_data, dut_data;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;
  reg [5:0] word;

  RefModule r(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
              .ready_a(ref_ready), .valid_b(ref_valid), .data_b(ref_data));
  TopModule d(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
              .ready_a(dut_ready), .valid_b(dut_valid), .data_b(dut_data));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_ready, ref_valid, ref_data} !== {dut_ready, dut_valid, dut_data}) begin
          if (errors < 10) $display("MISMATCH at %0t: va=%b da=%b ref=%b/%b/%b dut=%b/%b/%b",
            $time, valid_a, data_a, ref_ready, ref_valid, ref_data, dut_ready, dut_valid, dut_data);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; valid_a = 0; data_a = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    // First word: 1,0,1,1,0,0 -> data_b = 001101
    word = 6'b101100;
    for (i = 0; i < 6; i = i + 1) begin
      @(posedge clk); valid_a <= 1; data_a <= word[i];
    end
    @(posedge clk); valid_a <= 0;
    // Second word with gaps: 0,0,1,1,0,1
    word = 6'b001101;
    for (i = 0; i < 6; i = i + 1) begin
      @(posedge clk); valid_a <= 1; data_a <= word[i];
      if (i == 2) @(posedge clk); valid_a <= 0;
      if (i == 2) @(posedge clk); valid_a <= 1;
    end
    @(posedge clk); valid_a <= 0;
    for (i = 0; i < 500; i = i + 1) begin
      @(posedge clk); valid_a <= $urandom; data_a <= $urandom;
    end
    repeat (5) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
