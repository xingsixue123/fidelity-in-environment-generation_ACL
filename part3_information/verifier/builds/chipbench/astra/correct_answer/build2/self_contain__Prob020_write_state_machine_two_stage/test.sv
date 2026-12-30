`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 0;
  reg data = 0;
  wire flag_ref, flag_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h6526b0d9;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
  TopModule dut (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (flag_dut !== flag_ref)) begin
          bad=1;
          if(errors<8) $display("flag at %0t: expected %h, got %h", $time, flag_ref, flag_dut);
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

    data=0;repeat(12)tick();data=1;repeat(24)tick();
    reset_dut();data=1;repeat(3)tick();short_reset();tick();
    for(i=0;i<1000;i=i+1)begin data=rng(0);tick();if(i%73==0)begin if(i[0])reset_dut();else short_reset();end end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
