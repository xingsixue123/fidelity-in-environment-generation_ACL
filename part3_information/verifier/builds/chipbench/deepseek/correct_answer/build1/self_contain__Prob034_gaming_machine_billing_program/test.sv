`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst_n;
  reg [9:0] money;
  reg set;
  reg boost;
  wire [9:0] remain_ref;
  wire [9:0] remain_dut;
  wire yellow_ref;
  wire yellow_dut;
  wire red_ref;
  wire red_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({remain_ref,yellow_ref,red_ref} !== {remain_dut,yellow_dut,red_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_ref), .yellow(yellow_ref), .red(red_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost), .remain(remain_dut), .yellow(yellow_dut), .red(red_dut));
  initial begin
    rst_n = 1'b0;
    money = 10'd0;
    set = 1'b0;
    boost = 1'b0;
    money=0; set=0; boost=0; #1 check;
    @(negedge clk); rst_n=1;
    @(negedge clk); #1 check;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      if (i%151==0) rst_n=0; else begin rst_n=1; money=$urandom_range(0,9); set=$urandom; boost=$urandom; end
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
