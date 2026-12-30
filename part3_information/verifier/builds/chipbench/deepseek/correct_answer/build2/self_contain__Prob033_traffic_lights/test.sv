`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg pass_request;
  wire [7:0] clock_ref, clock_dut;
  wire red_ref, red_dut;
  wire yellow_ref, yellow_dut;
  wire green_ref, green_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {clock_ref, red_ref, yellow_ref, green_ref}, {clock_dut, red_dut, yellow_dut, green_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .pass_request(pass_request),
      .clock(clock_ref),
      .red(red_ref),
      .yellow(yellow_ref),
      .green(green_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .pass_request(pass_request),
      .clock(clock_dut),
      .red(red_dut),
      .yellow(yellow_dut),
      .green(green_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    pass_request = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      repeat (260) @(negedge clk);
      // pedestrian request during the long green phase
      @(negedge clk); pass_request <= 1;
      @(negedge clk); pass_request <= 0;
      repeat (120) @(negedge clk);
      for (i = 0; i < 2000; i = i + 1) begin
        @(negedge clk);
        pass_request <= (($urandom % 40) == 0);
        rst_n <= (($urandom % 1000) != 0);
      end
      repeat (20) @(negedge clk);
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
