`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst_n;
  reg [7:0] a;
  reg [7:0] b;
  reg [7:0] c;
  wire [7:0] d_ref, d_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({d_ref} !== {d_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {d_ref}, {d_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst_n(rst_n),
      .a(a),
      .b(b),
      .c(c),
      .d(d_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst_n(rst_n),
      .a(a),
      .b(b),
      .c(c),
      .d(d_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst_n = 0;
    a = 0;
    b = 0;
    c = 0;
    rst_n = 0;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst_n = 1;
    begin : stim_blk
      integer i;
      for (i = 0; i < 500; i = i + 1) begin
        @(negedge clk);
        a <= $urandom;
        b <= $urandom;
        c <= $urandom;
        if ((i % 5) == 0) b <= a;
        if ((i % 7) == 0) c <= a;
        if ((i % 11) == 0) begin a <= 8'd0; b <= 8'd255; c <= 8'd128; end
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
