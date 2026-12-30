`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg valid_a;
  reg data_a;
  wire ready_a_ref, ready_a_dut;
  wire valid_b_ref, valid_b_dut;
  wire [5:0] data_b_ref, data_b_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({ready_a_ref, valid_b_ref, data_b_ref} !== {ready_a_dut, valid_b_dut, data_b_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {ready_a_ref, valid_b_ref, data_b_ref}, {ready_a_dut, valid_b_dut, data_b_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .valid_a(valid_a),
      .data_a(data_a),
      .ready_a(ready_a_ref),
      .valid_b(valid_b_ref),
      .data_b(data_b_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .valid_a(valid_a),
      .data_a(data_a),
      .ready_a(ready_a_dut),
      .valid_b(valid_b_dut),
      .data_b(data_b_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    valid_a = 0;
    data_a = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i, w, b;
      for (w = 0; w < 30; w = w + 1) begin
        for (b = 0; b < 6; b = b + 1) begin
          @(negedge clk);
          valid_a <= 1;
          data_a <= (w + b) & 1;
          if ((w % 5) == 0 && b == 2) valid_a <= 0;
        end
        repeat ((w % 3) + 1) @(negedge clk);
      end
      for (i = 0; i < 600; i = i + 1) begin
        @(negedge clk);
        valid_a <= ($urandom % 4) != 0;
        data_a <= $urandom;
        rst_n <= (($urandom % 400) != 0);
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
