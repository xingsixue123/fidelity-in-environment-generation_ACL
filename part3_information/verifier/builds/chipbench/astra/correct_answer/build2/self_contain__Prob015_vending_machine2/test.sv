`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 0;
  reg d1 = 0;
  reg d2 = 0;
  reg sel = 0;
  wire out1_ref, out1_dut;
  wire out2_ref, out2_dut;
  wire out3_ref, out3_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h8a8043ae;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_ref), .out2(out2_ref), .out3(out3_ref));
  TopModule dut (.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel), .out1(out1_dut), .out2(out2_dut), .out3(out3_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (out1_dut !== out1_ref)) begin
          bad=1;
          if(errors<8) $display("out1 at %0t: expected %h, got %h", $time, out1_ref, out1_dut);
        end
        if ((1) && (out2_dut !== out2_ref)) begin
          bad=1;
          if(errors<8) $display("out2 at %0t: expected %h, got %h", $time, out2_ref, out2_dut);
        end
        if ((1) && (out3_dut !== out3_ref)) begin
          bad=1;
          if(errors<8) $display("out3 at %0t: expected %h, got %h", $time, out3_ref, out3_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk=1; #1; check();
      #4; clk=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst=1; #1; rst=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst=0; #1; check();
      #1; rst=1; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    for(i=0;i<2;i=i+1)for(j=0;j<3;j=j+1)begin sel=i;reset_dut();{d2,d1}=j+1;repeat(18)tick();end
    for(i=0;i<1600;i=i+1)begin d1=rng(0);d2=rng(0);sel=rng(0);tick();if(i%101==0)begin if(i[0])reset_dut();else short_reset();end end
    d1=0;d2=0;repeat(8)tick();
    reset_dut();sel=1;d1=0;d2=1;tick();tick();d2=0;short_reset();d1=1;tick();d1=0;tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
