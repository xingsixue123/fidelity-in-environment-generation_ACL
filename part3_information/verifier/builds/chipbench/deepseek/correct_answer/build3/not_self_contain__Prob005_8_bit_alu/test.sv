`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg [7:0] in_A;
  reg [7:0] in_B;
  reg [1:0] in_operation;
  wire [7:0] out_c_ref;
  wire [7:0] out_c_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  wire [7:0] ref_vec = {out_c_ref};
  wire [7:0] dut_vec = {out_c_dut};

  RefModule r (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_ref));
  TopModule d (.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(out_c_dut));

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
    in_A = 0;
    in_B = 0;
    in_operation = 0;
    #1 checking = 1;
    @(negedge clk);
    for (i = 0; i < 4; i = i + 1) begin
      in_operation = i;
      in_A = 8'h00; in_B = 8'h00; @(negedge clk);
      in_A = 8'hff; in_B = 8'h01; @(negedge clk);
      in_A = 8'h55; in_B = 8'haa; @(negedge clk);
      in_A = 8'h80; in_B = 8'hff; @(negedge clk);
      for (j = 0; j < 60; j = j + 1) begin
        in_A = $urandom; in_B = $urandom; @(negedge clk);
      end
    end

    repeat (300) begin
      in_A = $urandom;
      in_B = $urandom;
      in_operation = $urandom;
      @(negedge clk);
    end
    @(negedge clk); #1 checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
