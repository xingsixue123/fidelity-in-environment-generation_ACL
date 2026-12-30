`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst;
  reg we_i;
  reg [4:0] waddr_i;
  reg [4:0] raddr_i;
  reg [31:0] data_i;
  reg [31:0] excepttype_i;
  reg [5:0] int_i;
  reg [31:0] current_inst_addr_i;
  reg is_in_delayslot_i;
  wire [31:0] data_o_ref;
  wire [31:0] data_o_dut;
  wire [31:0] count_o_ref;
  wire [31:0] count_o_dut;
  wire [31:0] compare_o_ref;
  wire [31:0] compare_o_dut;
  wire [31:0] status_o_ref;
  wire [31:0] status_o_dut;
  wire [31:0] cause_o_ref;
  wire [31:0] cause_o_dut;
  wire [31:0] epc_o_ref;
  wire [31:0] epc_o_dut;
  wire [31:0] config_o_ref;
  wire [31:0] config_o_dut;
  wire [31:0] prid_o_ref;
  wire [31:0] prid_o_dut;
  wire timer_int_o_ref;
  wire timer_int_o_dut;
    integer i, a;
  integer errors = 0;
  integer samples = 0;
  time first_error = 0;
  task check;
    begin
      if ({data_o_ref,count_o_ref,compare_o_ref,status_o_ref,cause_o_ref,epc_o_ref,config_o_ref,prid_o_ref,timer_int_o_ref} !== {data_o_dut,count_o_dut,compare_o_dut,status_o_dut,cause_o_dut,epc_o_dut,config_o_dut,prid_o_dut,timer_int_o_dut}) begin
        errors = errors + 1;
        if (errors == 1) first_error = $time;
      end
      samples = samples + 1;
    end
  endtask
  RefModule gold (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
  TopModule dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));
  initial begin
    rst = 1'b1;
    we_i = 1'b0;
    waddr_i = 5'd0;
    raddr_i = 5'd0;
    data_i = 32'd0;
    excepttype_i = 32'd0;
    int_i = 6'd0;
    current_inst_addr_i = 32'd0;
    is_in_delayslot_i = 1'b0;
    rst=1; we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0; current_inst_addr_i=0; is_in_delayslot_i=0;
    @(negedge clk);
    @(negedge clk);
    #1 check;
    rst=0;
    #1 check;
    // read all registers while counting
    for (a=0;a<32;a=a+1) begin
      @(negedge clk); raddr_i=a[4:0]; #1 check;
    end
    // set compare to a small value and watch the timer interrupt
    @(negedge clk); we_i=1; waddr_i=5'd11; data_i=32'd12; raddr_i=5'd11; #1 check;
    @(negedge clk); we_i=0; #1 check;
    repeat(20) begin @(negedge clk); #1 check; end
    // write every register
    @(negedge clk); we_i=1; waddr_i=5'd9; data_i=32'h500; #1 check;
    @(negedge clk); waddr_i=5'd12; data_i=32'h10000002; #1 check;
    @(negedge clk); waddr_i=5'd13; data_i=32'h00c00300; #1 check;
    @(negedge clk); waddr_i=5'd14; data_i=32'h12345678; #1 check;
    @(negedge clk); we_i=0; #1 check;
    for (i=0;i<800;i=i+1) begin
      @(negedge clk);
      we_i = $urandom;
      waddr_i = $urandom_range(0,20);
      raddr_i = $urandom_range(0,20);
      data_i = $urandom;
      int_i = $urandom;
      current_inst_addr_i = $urandom;
      is_in_delayslot_i = $urandom;
      case ($urandom_range(0,9))
        0: excepttype_i=32'h00000000;
        1: excepttype_i=32'h00000001;
        2: excepttype_i=32'h00000008;
        3: excepttype_i=32'h0000000a;
        4: excepttype_i=32'h0000000c;
        5: excepttype_i=32'h0000000d;
        6: excepttype_i=32'h0000000e;
        default: excepttype_i=$urandom;
      endcase
      #1 check;
    end
    $finish;
  end
  final begin
    if (errors != 0) $display("Hint: first mismatch at %0t", first_error);
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
  initial begin
    #200000;
    $display("TIMEOUT");
    $finish;
  end
endmodule
