`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg read_en = 0;
  reg write_en = 0;
  reg [7:0] read_addr = 0;
  reg [7:0] write_addr = 0;
  reg [3:0] write_data = 0;
  wire [3:0] read_data_ref, read_data_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hb8ab04e8;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (read_data_dut !== read_data_ref)) begin
          bad=1;
          if(errors<8) $display("read_data at %0t: expected %h, got %h", $time, read_data_ref, read_data_dut);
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

    read_en=1;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
    for(i=0;i<16;i=i+1)begin
      write_en=1;read_en=1;
      for(j=0;j<8;j=j+1)begin read_addr=j;write_addr=j;write_data=i^j;tick();tick();end
      write_en=0;for(j=0;j<8;j=j+1)begin read_addr=j;tick();end
    end
    for(i=0;i<1200;i=i+1)begin read_en=rng(0);write_en=rng(0);read_addr=rng(0)%8;write_addr=rng(0)%8;write_data=rng(0);tick();if(i%173==0)begin if(i[0])reset_dut();else short_reset();end end
    read_en=0;write_en=1;repeat(16)begin write_data=rng(0);write_addr=rng(0)%8;tick();end
    reset_dut();read_en=1;write_en=0;for(i=0;i<8;i=i+1)begin read_addr=i;tick();end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
