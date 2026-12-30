`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n, pass_request;
  wire [7:0] ref_clock, dut_clock;
  wire ref_red, ref_yellow, ref_green, dut_red, dut_yellow, dut_green;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i;

  RefModule r(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
              .clock(ref_clock), .red(ref_red), .yellow(ref_yellow), .green(ref_green));
  TopModule d(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
              .clock(dut_clock), .red(dut_red), .yellow(dut_yellow), .green(dut_green));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ref_clock, ref_red, ref_yellow, ref_green} !== {dut_clock, dut_red, dut_yellow, dut_green}) begin
          if (errors < 10) $display("MISMATCH at %0t: pr=%b ref=%0d/%b%b%b dut=%0d/%b%b%b",
            $time, pass_request, ref_clock, ref_red, ref_yellow, ref_green,
            dut_clock, dut_red, dut_yellow, dut_green);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end

  initial begin
    rst_n = 0; pass_request = 0;
    repeat (2) @(posedge clk);
    @(posedge clk); rst_n <= 1;
    @(posedge clk); check_en = 1;
    for (i = 0; i < 250; i = i + 1) begin
      @(posedge clk);
      pass_request <= (i == 40) || (i == 100) || (i == 160) || (i == 220);
    end
    for (i = 0; i < 300; i = i + 1) begin
      @(posedge clk); pass_request <= ($urandom % 16 == 0);
    end
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
