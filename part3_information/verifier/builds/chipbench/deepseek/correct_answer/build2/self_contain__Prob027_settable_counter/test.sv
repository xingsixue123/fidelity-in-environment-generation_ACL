`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg set;
  reg [3:0] set_num;
  wire zero_ref, zero_dut;
  wire [3:0] number_ref, number_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({zero_ref, number_ref} !== {zero_dut, number_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {zero_ref, number_ref}, {zero_dut, number_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .set(set),
      .set_num(set_num),
      .zero(zero_ref),
      .number(number_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .set(set),
      .set_num(set_num),
      .zero(zero_dut),
      .number(number_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    set = 0;
    set_num = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      for (i = 0; i < 700; i = i + 1) begin
        @(negedge clk);
        set <= (($urandom % 4) == 0);
        set_num <= $urandom;
        rst_n <= (($urandom % 500) != 0);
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
