`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg set = 0;
  reg [3:0] set_num = 0;
  wire zero_ref, zero_dut;
  wire [3:0] number_ref, number_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h7c3c1176;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_ref), .number(number_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_dut), .number(number_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (zero_dut !== zero_ref)) begin
          bad=1;
          if(errors<8) $display("zero at %0t: expected %h, got %h", $time, zero_ref, zero_dut);
        end
        if ((1) && (number_dut !== number_ref)) begin
          bad=1;
          if(errors<8) $display("number at %0t: expected %h, got %h", $time, number_ref, number_dut);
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

    repeat(40)tick();for(i=0;i<16;i=i+1)begin set=1;set_num=i;tick();tick();set=0;repeat(18)tick();end
    for(i=0;i<500;i=i+1)begin set=rng(0);set_num=rng(0);tick();if(i%71==0)begin if(i[0])reset_dut();else short_reset();end end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
