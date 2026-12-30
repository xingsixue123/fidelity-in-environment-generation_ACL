`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg data = 0;
  reg data_valid = 0;
  wire match_ref, match_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hbe1e08bb;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(match_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (match_dut !== match_ref)) begin
          bad=1;
          if(errors<8) $display("match at %0t: expected %h, got %h", $time, match_ref, match_dut);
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
      rst_n=1; #1; rst_n=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst_n=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst_n=0; #1; check();
      #1; rst_n=1; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    for(i=0;i<256;i=i+1)begin data_valid=1;for(j=7;j>=0;j=j-1)begin data=(i>>j)&1;tick();end end
    for(i=0;i<2000;i=i+1)begin data=rng(0);data_valid=(rng(0)%3!=0);tick();if(i%179==0)begin if(i[0])reset_dut();else short_reset();end end
    reset_dut();data_valid=1;data=0;tick();data=1;tick();tick();short_reset();data=0;tick();
    data=1;tick();tick();data=0;tick();short_reset();tick();
    data_valid=0;repeat(8)tick();
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
