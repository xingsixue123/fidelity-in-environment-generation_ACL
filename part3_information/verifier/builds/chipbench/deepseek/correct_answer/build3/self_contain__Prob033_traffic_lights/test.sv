`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst_n;
  reg pass_request;
  wire [7:0] clock_ref;
  wire [7:0] clock_dut;
  wire red_ref;
  wire red_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire green_ref;
  wire green_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [10:0] ref_vec = {clock_ref, red_ref, yellow_ref, green_ref};
  wire [10:0] dut_vec = {clock_dut, red_dut, yellow_dut, green_dut};

  RefModule r (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule d (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
    rst_n = 0;
    pass_request = 0;
    rst_n = 0;
    #22;
    rst_n = 1;
    checking = 1;
    @(posedge clk);
    for (i = 0; i < 600; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst_n = 0; #1; check; #2; rst_n = 1;
      end
      @(posedge clk);
      pass_request <= (($urandom % 8) == 0);
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
