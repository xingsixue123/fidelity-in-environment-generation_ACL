`timescale 1ns/1ps
module tb;
  reg  clk;
  reg  rst;
  reg  we_i;
  reg [4:0] waddr_i;
  reg [4:0] raddr_i;
  reg [31:0] data_i;
  reg [31:0] excepttype_i;
  reg [5:0] int_i;
  reg [31:0] current_inst_addr_i;
  reg  is_in_delayslot_i;
  wire [31:0] ref_data_o, dut_data_o;
  wire [31:0] ref_count_o, dut_count_o;
  wire [31:0] ref_compare_o, dut_compare_o;
  wire [31:0] ref_status_o, dut_status_o;
  wire [31:0] ref_cause_o, dut_cause_o;
  wire [31:0] ref_epc_o, dut_epc_o;
  wire [31:0] ref_config_o, dut_config_o;
  wire [31:0] ref_prid_o, dut_prid_o;
  wire  ref_timer_int_o, dut_timer_int_o;
  RefModule ref_u (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(ref_data_o), .count_o(ref_count_o), .compare_o(ref_compare_o), .status_o(ref_status_o), .cause_o(ref_cause_o), .epc_o(ref_epc_o), .config_o(ref_config_o), .prid_o(ref_prid_o), .timer_int_o(ref_timer_int_o));
  TopModule dut_u (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(dut_data_o), .count_o(dut_count_o), .compare_o(dut_compare_o), .status_o(dut_status_o), .cause_o(dut_cause_o), .epc_o(dut_epc_o), .config_o(dut_config_o), .prid_o(dut_prid_o), .timer_int_o(dut_timer_int_o));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_data_o !== dut_data_o) || (ref_count_o !== dut_count_o) || (ref_compare_o !== dut_compare_o) || (ref_status_o !== dut_status_o) || (ref_cause_o !== dut_cause_o) || (ref_epc_o !== dut_epc_o) || (ref_config_o !== dut_config_o) || (ref_prid_o !== dut_prid_o) || (ref_timer_int_o !== dut_timer_int_o)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial begin clk=0; forever #5 clk=~clk; end
  initial we_i=0;
  initial waddr_i=0;
  initial raddr_i=0;
  initial data_i=0;
  initial excepttype_i=0;
  initial int_i=0;
  initial current_inst_addr_i=0;
  initial is_in_delayslot_i=0;
  always @(posedge clk) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    rst=1;
    #2;
    repeat (2) @(posedge clk); #1; testing=1;
    repeat (3) @(negedge clk);
    rst=0;
    for (i=0;i<700;i=i+1) begin
      @(negedge clk);
      we_i=(i<2)?1:($urandom%4!=0);
      waddr_i=(i==0)?9:((i==1)?11:$urandom);
      raddr_i=$urandom;
      data_i=(i==0)?0:((i==1)?3:$urandom);
      excepttype_i=(i<4)?0:((i%37==0)?1:((i%37==1)?8:((i%37==2)?10:((i%37==3)?12:((i%37==4)?13:((i%37==5)?14:0))))));
      int_i=$urandom;
      current_inst_addr_i=$urandom;
      is_in_delayslot_i=$urandom;
      if(i==350) rst=1; if(i==353) rst=0;
      #1; check;
    end
    repeat (5) @(negedge clk);
    completed=1;
    $finish;
  end
endmodule
