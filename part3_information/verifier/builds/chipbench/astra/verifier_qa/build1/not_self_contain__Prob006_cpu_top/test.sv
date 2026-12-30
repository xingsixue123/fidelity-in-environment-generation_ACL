`timescale 1ns/1ps
module tb;
  reg clk=0;
  reg reset_n=0;
  reg inputReady=0;
  wire readM_ref;
  wire readM_dut;
  wire [15:0] address_ref;
  wire [15:0] address_dut;
  wire [15:0] num_inst_ref;
  wire [15:0] num_inst_dut;
  wire [15:0] output_port_ref;
  wire [15:0] output_port_dut;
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

wire [15:0] data_ref_bus,data_dut_bus;
reg [15:0] memory[0:255];
reg [15:0] memory_word;
assign data_ref_bus=inputReady ? memory_word:16'bz;
assign data_dut_bus=inputReady ? memory_word:16'bz;
function automatic [15:0] itype(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);
 itype={op,rs,rt,imm};
endfunction
function automatic [15:0] rtype(input [1:0] rs,rt,rd,input [5:0] func);
 rtype={4'hf,rs,rt,rd,func};
endfunction

  RefModule ref_inst(.data(data_ref_bus), .clk(clk), .reset_n(reset_n), .inputReady(inputReady), .readM(readM_ref), .address(address_ref), .num_inst(num_inst_ref), .output_port(output_port_ref));
  TopModule dut_inst(.data(data_dut_bus), .clk(clk), .reset_n(reset_n), .inputReady(inputReady), .readM(readM_dut), .address(address_dut), .num_inst(num_inst_dut), .output_port(output_port_dut));

  always #5 clk = ~clk;
  task check;
    begin
      samples=samples+1;
      if (!same(readM_ref, readM_dut, 1) ||
          !same(address_ref, address_dut, 16) ||
          !same(num_inst_ref, num_inst_dut, 16) ||
          !same(output_port_ref, output_port_dut, 16)) begin
        errors=errors+1;
        if(errors<=8) $display("Mismatch at %0t", $time);
      end
      
    end
  endtask
  always @(posedge clk or negedge clk) begin #1; check; end
  always @(negedge reset_n) begin #1; check; end

  task tick; begin @(negedge clk); #2; end endtask

  initial begin

for(i=0;i<256;i=i+1) memory[i]=16'h9018;
memory[0]=itype(4,0,0,5);
memory[1]=itype(4,0,1,7);
memory[2]=rtype(0,1,2,0);
memory[3]=rtype(2,0,0,28);
memory[4]=itype(6,0,3,8'h80);
memory[5]=itype(5,3,3,8'h3d);
memory[6]=rtype(3,0,0,28);
memory[7]=itype(4,1,1,-12);
memory[8]=rtype(2,0,2,1);
memory[9]=rtype(1,2,0,3);
memory[10]=rtype(0,0,0,28);
memory[11]=itype(1,0,2,3);
memory[12]=itype(4,0,0,99);
memory[13]=rtype(0,0,0,28);
memory[14]=itype(1,0,1,3);
memory[15]=itype(4,1,1,1);
memory[16]=rtype(1,0,0,28);
memory[17]=itype(1,1,0,3);
memory[18]=16'h900f;
memory[20]=rtype(2,0,0,28);
memory[21]=itype(5,0,2,8'h81);
memory[22]=rtype(2,0,0,28);
memory[23]=16'h9018;
memory[24]=16'h9018;

    reset_n=1; #2; reset_n=0; #21; reset_n=1;

for(i=0;i<2200;i=i+1) begin
 tick;
 inputReady=0;
 if(readM_ref || readM_dut) begin
   memory_word=memory[readM_ref ? address_ref[7:0]:address_dut[7:0]];
   inputReady=(rng()%4)!=0;
 end
 if(i==1050) begin
   inputReady=0; #1; reset_n=0; #6; reset_n=1;
 end
end

    #12; $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
