`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg rst=0;
  reg we_i=0;
  reg [4:0] waddr_i=0;
  reg [4:0] raddr_i=0;
  reg [31:0] data_i=0;
  reg [31:0] excepttype_i=0;
  reg [5:0] int_i=0;
  reg [31:0] current_inst_addr_i=0;
  reg is_in_delayslot_i=0;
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
  integer errors=0, samples=0;
  integer i,j,k;
  reg [31:0] seed=32'h58ab1e37;
  function automatic [31:0] rng;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  // Only X bits in the reference are wildcards; Z must match exactly.
  function automatic same(input [255:0] a,b, input integer n);
    integer bitno;
    begin same=1; for(bitno=0;bitno<n;bitno=bitno+1)
      if(a[bitno] !== 1'bx && a[bitno] !== b[bitno]) same=0;
    end
  endfunction

task write_reg(input [4:0] addr,input [31:0] value);
 begin tick; we_i=1; waddr_i=addr; data_i=value; excepttype_i=0; tick; we_i=0; end
endtask

  RefModule ref_inst(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
  TopModule dut_inst(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(data_o_ref, data_o_dut, 32) ||
          !same(count_o_ref, count_o_dut, 32) ||
          !same(compare_o_ref, compare_o_dut, 32) ||
          !same(status_o_ref, status_o_dut, 32) ||
          !same(cause_o_ref, cause_o_dut, 32) ||
          !same(epc_o_ref, epc_o_dut, 32) ||
          !same(config_o_ref, config_o_dut, 32) ||
          !same(prid_o_ref, prid_o_dut, 32) ||
          !same(timer_int_o_ref, timer_int_o_dut, 1)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

    rst=0; #2; rst=1; #21; rst=0;

// Address zero is used only immediately after reset, while data_o holds zero.
tick; raddr_i=9;
write_reg(11,20); repeat(25) tick;
write_reg(11,0); repeat(5) tick;
write_reg(9,32'hfffffffd); repeat(6) tick;
write_reg(11,15); repeat(20) tick;
for(i=0;i<80;i=i+1) begin
 write_reg(12,32'h10000000); raddr_i=12;
 tick; current_inst_addr_i=rng(); is_in_delayslot_i=i%2;
 case(i%5) 0:excepttype_i=1; 1:excepttype_i=8; 2:excepttype_i=10; 3:excepttype_i=12; 4:excepttype_i=13; endcase
 tick; excepttype_i=0; raddr_i=14;
 tick; current_inst_addr_i=rng(); is_in_delayslot_i=!is_in_delayslot_i; excepttype_i=8;
 tick; excepttype_i=0; raddr_i=13;
 tick; excepttype_i=1;
 tick; excepttype_i=14;
 tick; excepttype_i=0;
 write_reg(14,rng());
 for(j=11;j<=16;j=j+1) begin tick; raddr_i=j; end
end
repeat(400) begin
 tick; raddr_i=(rng()%7); if(raddr_i==0) raddr_i=9; else raddr_i=raddr_i+10;
 we_i=(rng()%4)==0; excepttype_i=0;
 case(rng()%4) 0:waddr_i=9; 1:waddr_i=11; 2:waddr_i=12; 3:waddr_i=14; endcase
 data_i=rng();
end
tick; we_i=0; repeat(10) tick;

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
