`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg valid_in;
  reg [23:0] data_in;
  wire valid_out_ref, valid_out_dut;
  wire [127:0] data_out_ref, data_out_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({valid_out_ref, data_out_ref} !== {valid_out_dut, data_out_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {valid_out_ref, data_out_ref}, {valid_out_dut, data_out_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .valid_in(valid_in),
      .data_in(data_in),
      .valid_out(valid_out_ref),
      .data_out(data_out_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .valid_in(valid_in),
      .data_in(data_in),
      .valid_out(valid_out_dut),
      .data_out(data_out_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    valid_in = 0;
    data_in = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      for (i = 0; i < 2000; i = i + 1) begin
        @(negedge clk);
        valid_in <= ($urandom % 10) != 0;
        data_in <= $urandom;
        rst_n <= (($urandom % 700) != 0);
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
