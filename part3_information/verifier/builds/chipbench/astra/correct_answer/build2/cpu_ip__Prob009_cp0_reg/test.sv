`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst = 0;
  reg we_i = 0;
  reg [4:0] waddr_i = 0;
  reg [4:0] raddr_i = 0;
  reg [31:0] data_i = 0;
  reg [31:0] excepttype_i = 0;
  reg [5:0] int_i = 0;
  reg [31:0] current_inst_addr_i = 0;
  reg is_in_delayslot_i = 0;
  wire [31:0] data_o_ref, data_o_dut;
  wire [31:0] count_o_ref, count_o_dut;
  wire [31:0] compare_o_ref, compare_o_dut;
  wire [31:0] status_o_ref, status_o_dut;
  wire [31:0] cause_o_ref, cause_o_dut;
  wire [31:0] epc_o_ref, epc_o_dut;
  wire [31:0] config_o_ref, config_o_dut;
  wire [31:0] prid_o_ref, prid_o_dut;
  wire timer_int_o_ref, timer_int_o_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'hf1bbcdc8;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
  TopModule dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if (((rst || raddr_i==9 || raddr_i==11 || raddr_i==12 || raddr_i==13 || raddr_i==14 || raddr_i==15 || raddr_i==16)) && (data_o_dut !== data_o_ref)) begin
          bad=1;
          if(errors<8) $display("data_o at %0t: expected %h, got %h", $time, data_o_ref, data_o_dut);
        end
        if ((1) && (count_o_dut !== count_o_ref)) begin
          bad=1;
          if(errors<8) $display("count_o at %0t: expected %h, got %h", $time, count_o_ref, count_o_dut);
        end
        if ((1) && (compare_o_dut !== compare_o_ref)) begin
          bad=1;
          if(errors<8) $display("compare_o at %0t: expected %h, got %h", $time, compare_o_ref, compare_o_dut);
        end
        if ((1) && (status_o_dut !== status_o_ref)) begin
          bad=1;
          if(errors<8) $display("status_o at %0t: expected %h, got %h", $time, status_o_ref, status_o_dut);
        end
        if ((1) && (cause_o_dut !== cause_o_ref)) begin
          bad=1;
          if(errors<8) $display("cause_o at %0t: expected %h, got %h", $time, cause_o_ref, cause_o_dut);
        end
        if ((1) && (epc_o_dut !== epc_o_ref)) begin
          bad=1;
          if(errors<8) $display("epc_o at %0t: expected %h, got %h", $time, epc_o_ref, epc_o_dut);
        end
        if ((1) && (config_o_dut !== config_o_ref)) begin
          bad=1;
          if(errors<8) $display("config_o at %0t: expected %h, got %h", $time, config_o_ref, config_o_dut);
        end
        if ((1) && (prid_o_dut !== prid_o_ref)) begin
          bad=1;
          if(errors<8) $display("prid_o at %0t: expected %h, got %h", $time, prid_o_ref, prid_o_dut);
        end
        if ((1) && (timer_int_o_dut !== timer_int_o_ref)) begin
          bad=1;
          if(errors<8) $display("timer_int_o at %0t: expected %h, got %h", $time, timer_int_o_ref, timer_int_o_dut);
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
      rst=0; #1; rst=1; #1;
      tick(); checking=1; tick();
      rst=0; #1; check();
    end
  endtask

task write_reg(input [4:0] addr,input [31:0] value);
 begin we_i=1;waddr_i=addr;data_i=value;excepttype_i=0;tick();we_i=0;end
endtask
  initial begin
    reset_dut();

    for(i=0;i<32;i=i+1)begin raddr_i=i;tick();end
    write_reg(9,32'hfffffffe);repeat(5)tick();write_reg(9,0);write_reg(11,6);repeat(14)tick();
    write_reg(11,0);repeat(5)tick();write_reg(9,100);write_reg(11,101);tick();tick();write_reg(11,200);
    for(i=0;i<32;i=i+1)begin write_reg(i,32'hffffffff);raddr_i=i;tick();end
    reset_dut();
    for(i=0;i<2;i=i+1)for(j=0;j<5;j=j+1)begin
      write_reg(12,32'h10000000);is_in_delayslot_i=i;current_inst_addr_i=32'h80000004+j*4;
      case(j)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;endcase
      tick();current_inst_addr_i=32'h456;is_in_delayslot_i=!i;tick();
      excepttype_i=14;tick();excepttype_i=0;tick();
    end
    for(i=0;i<2000;i=i+1)begin
      we_i=rng(0)%3==0;waddr_i=9+rng(0)%8;raddr_i=(i%32);data_i=rng(0);
      int_i=rng(0);is_in_delayslot_i=rng(0);current_inst_addr_i=rng(0);
      case(rng(0)%12)0:excepttype_i=1;1:excepttype_i=8;2:excepttype_i=10;3:excepttype_i=12;4:excepttype_i=13;5:excepttype_i=14;6:excepttype_i=32'hfeed;default:excepttype_i=0;endcase
      tick();if(i%197==0)reset_dut();
    end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
