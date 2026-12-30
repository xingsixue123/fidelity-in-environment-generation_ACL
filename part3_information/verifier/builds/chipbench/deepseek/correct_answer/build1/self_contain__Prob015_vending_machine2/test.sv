`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst;
  reg d1;
  reg d2;
  reg sel;
  wire out1_ref;
  wire out1_dut;
  wire out2_ref;
  wire out2_dut;
  wire out3_ref;
  wire out3_dut;
    integer i;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({out1_ref,out2_ref,out3_ref} !== {out1_dut,out2_dut,out3_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
  TopModule dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
  initial begin
    rst = 1'b0;
    d1 = 1'b0;
    d2 = 1'b0;
    sel = 1'b0;
    d1=0; d2=0; sel=0; #1 check;
    @(negedge clk); rst=1;
    @(negedge clk); #1 check;
    for (i=0;i<800;i=i+1) begin
      @(negedge clk);
      if (i%137==0) begin rst=0; d1=0; d2=0; end
      else begin rst=1; d1=$urandom; d2=$urandom; sel=$urandom; end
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
