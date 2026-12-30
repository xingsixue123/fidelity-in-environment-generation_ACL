`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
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
  RefModule ref_inst (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(ref_data_o), .count_o(ref_count_o), .compare_o(ref_compare_o), .status_o(ref_status_o), .cause_o(ref_cause_o), .epc_o(ref_epc_o), .config_o(ref_config_o), .prid_o(ref_prid_o), .timer_int_o(ref_timer_int_o));
  TopModule dut_inst (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(dut_data_o), .count_o(dut_count_o), .compare_o(dut_compare_o), .status_o(dut_status_o), .cause_o(dut_cause_o), .epc_o(dut_epc_o), .config_o(dut_config_o), .prid_o(dut_prid_o), .timer_int_o(dut_timer_int_o));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_data_o, ref_count_o, ref_compare_o, ref_status_o, ref_cause_o, ref_epc_o, ref_config_o, ref_prid_o, ref_timer_int_o} !== {dut_data_o, dut_count_o, dut_compare_o, dut_status_o, dut_cause_o, dut_epc_o, dut_config_o, dut_prid_o, dut_timer_int_o}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst=1;
  initial we_i=0;
  initial waddr_i=0;
  initial raddr_i=0;
  initial data_i=0;
  initial excepttype_i=0;
  initial int_i=0;
  initial current_inst_addr_i=0;
  initial is_in_delayslot_i=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst=0;
    #1; check;
    repeat (800) begin
      @(negedge clk);
      we_i=($urandom%4==0);
      case ($urandom%7) 0: waddr_i=9; 1: waddr_i=11; 2: waddr_i=12; 3: waddr_i=13; 4: waddr_i=14; 5: waddr_i=15; 6: waddr_i=16; endcase
      case ($urandom%7) 0: raddr_i=9; 1: raddr_i=11; 2: raddr_i=12; 3: raddr_i=13; 4: raddr_i=14; 5: raddr_i=15; 6: raddr_i=16; endcase
      data_i=$urandom;
      case ($urandom%8) 0: excepttype_i=0; 1: excepttype_i=1; 2: excepttype_i=8; 3: excepttype_i=10; 4: excepttype_i=12; 5: excepttype_i=13; 6: excepttype_i=14; default: excepttype_i=$urandom; endcase
      int_i=$urandom;
      current_inst_addr_i=$urandom;
      is_in_delayslot_i=($urandom%4==0) && (excepttype_i!=12);
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst=1; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst=0; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
