`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg pass_request = 0;
  wire [7:0] clock_ref, clock_dut;
  wire red_ref, red_dut;
  wire yellow_ref, yellow_dut;
  wire green_ref, green_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h93517213;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (clock_dut !== clock_ref)) begin
          bad=1;
          if(errors<8) $display("clock at %0t: expected %h, got %h", $time, clock_ref, clock_dut);
        end
        if ((1) && (red_dut !== red_ref)) begin
          bad=1;
          if(errors<8) $display("red at %0t: expected %h, got %h", $time, red_ref, red_dut);
        end
        if ((1) && (yellow_dut !== yellow_ref)) begin
          bad=1;
          if(errors<8) $display("yellow at %0t: expected %h, got %h", $time, yellow_ref, yellow_dut);
        end
        if ((1) && (green_dut !== green_ref)) begin
          bad=1;
          if(errors<8) $display("green at %0t: expected %h, got %h", $time, green_ref, green_dut);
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

    repeat(240)tick();
    for(i=0;i<75;i=i+1)begin reset_dut();pass_request=0;repeat(i+3)tick();pass_request=1;tick();pass_request=0;repeat(85)tick();end
    pass_request=1;repeat(150)tick();
    for(i=0;i<800;i=i+1)begin pass_request=(rng(0)%8==0);tick();if(i%193==0)begin if(i[0])reset_dut();else short_reset();end end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
