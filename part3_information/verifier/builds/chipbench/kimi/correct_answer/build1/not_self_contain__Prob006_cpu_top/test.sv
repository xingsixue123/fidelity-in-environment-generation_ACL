`timescale 1ns/1ps
module tb;
 reg clk=0,reset_n=0,inputReady=1;
 wire readM_ref,readM_dut;
 wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
 tri [15:0] data_ref,data_dut;
 reg [15:0] mem_ref[0:65535];
 reg [15:0] mem_dut[0:65535];
 integer errors=0,samples=0,i;
 always #5 clk=~clk;
 assign data_ref=readM_ref?mem_ref[address_ref]:16'bz;
 assign data_dut=readM_dut?mem_dut[address_dut]:16'bz;
 RefModule ref_i(.readM(readM_ref),.address(address_ref),.data(data_ref),.inputReady,.reset_n,.clk,.num_inst(num_inst_ref),.output_port(output_port_ref));
 TopModule dut_i(.readM(readM_dut),.address(address_dut),.data(data_dut),.inputReady,.reset_n,.clk,.num_inst(num_inst_dut),.output_port(output_port_dut));
 task check;begin #1;samples=samples+1;if({readM_ref,address_ref,data_ref,num_inst_ref,output_port_ref}!=={readM_dut,address_dut,data_dut,num_inst_dut,output_port_dut})errors=errors+1;end endtask
 task tick;begin @(posedge clk);check;end endtask
 // Capture stores in both independent memory models.
 always @(posedge clk)begin
  if(inputReady&&!readM_ref&&data_ref!==16'bz)mem_ref[address_ref]<=data_ref;
  if(inputReady&&!readM_dut&&data_dut!==16'bz)mem_dut[address_dut]<=data_dut;
 end
 initial begin
  for(i=0;i<256;i=i+1)begin mem_ref[i]=16'hf000;mem_dut[i]=16'hf000;end
  // LHI, ADI, ORI, all R ALU operations, memory, WWD, JAL and HLT.
  mem_ref[0]=16'h60_12;mem_ref[1]=16'h40_01;mem_ref[2]=16'h51_0f;
  mem_ref[3]={4'hf,2'd0,2'd1,2'd2,6'd0}; // ADD r2=r0+r1
  mem_ref[4]={4'hf,2'd2,2'd1,2'd3,6'd1}; // SUB r3=r2-r1
  mem_ref[5]={4'hf,2'd2,2'd1,2'd0,6'd2}; // AND
  mem_ref[6]={4'hf,2'd2,2'd1,2'd0,6'd3}; // OR
  mem_ref[7]={4'hf,2'd2,2'd0,2'd0,6'd4}; // NOT
  mem_ref[8]={4'hf,2'd2,2'd0,2'd0,6'd5}; // TCP
  mem_ref[9]={4'hf,2'd2,2'd0,2'd0,6'd6}; // SHL
  mem_ref[10]={4'hf,2'd2,2'd0,2'd0,6'd7};// SHR
  mem_ref[11]={4'h8,2'd0,2'd2,8'h20};    // SWD r2,[r0+20]
  mem_ref[12]={4'h7,2'd0,2'd3,8'h20};    // LWD r3,[r0+20]
  mem_ref[13]={4'hf,2'd3,2'd0,2'd0,6'd28};// WWD
  mem_ref[14]=16'ha012;                  // JAL 18, link in r3
  mem_ref[15]=16'hf000;
  mem_ref[18]={4'hf,2'd3,2'd0,2'd0,6'd28};
  mem_ref[19]={4'hf,2'd0,2'd0,2'd0,6'd29};// HLT
  for(i=0;i<20;i=i+1)mem_dut[i]=mem_ref[i];
  #1;check;tick;reset_n=1;
  repeat(100)begin @(negedge clk);inputReady=($urandom%4!=0);tick;end
  // Reset from a non-fetch state and run with no memory wait states.
  reset_n=0;#1;check;tick;reset_n=1;inputReady=1;repeat(70)tick;
  // A second program covers taken/not-taken branches and every jump form.
  reset_n=0;#1;check;
  for(i=0;i<64;i=i+1)begin mem_ref[i]={4'hf,2'd0,2'd0,2'd0,6'd29};mem_dut[i]=mem_ref[i];end
  mem_ref[0]=16'h6000;                       // LHI r0,0
  mem_ref[1]=16'h4001;                       // ADI r0,r0,1
  mem_ref[2]={4'h1,2'd0,2'd0,8'd2};         // BEQ taken to 4
  mem_ref[3]={4'hf,2'd0,2'd0,2'd0,6'd28};   // skipped
  mem_ref[4]={4'h0,2'd0,2'd0,8'd2};         // BNE not taken
  mem_ref[5]={4'h2,2'd0,2'd0,8'd2};         // BGZ taken to 7
  mem_ref[6]={4'hf,2'd0,2'd0,2'd0,6'd28};   // skipped
  mem_ref[7]={4'h3,2'd0,2'd0,8'd2};         // BLZ not taken
  mem_ref[8]=16'h41fe;                       // ADI r1,r0,-2
  mem_ref[9]={4'h3,2'd1,2'd0,8'd2};         // BLZ taken to 11
  mem_ref[10]={4'hf,2'd0,2'd0,2'd0,6'd28};  // skipped
  mem_ref[11]=16'h900e;                      // JMP 14
  mem_ref[14]=16'ha011;                      // JAL 17
  mem_ref[17]=16'h6400;                      // LHI r1,0
  mem_ref[18]=16'h4516;                      // ADI r1,r1,22
  mem_ref[19]={4'hf,2'd1,2'd0,2'd0,6'd25};  // JPR r1 -> 22
  mem_ref[22]=16'h6000;                      // LHI r0,0
  mem_ref[23]=16'h401a;                      // ADI r0,r0,26
  mem_ref[24]={4'hf,2'd0,2'd0,2'd2,6'd26};  // JRL r0 -> 26, r2=25
  mem_ref[26]={4'hf,2'd2,2'd0,2'd0,6'd28};  // WWD r2
  mem_ref[27]={4'hf,2'd0,2'd0,2'd0,6'd29};  // HLT
  for(i=0;i<28;i=i+1)mem_dut[i]=mem_ref[i];
  tick;reset_n=1;repeat(140)begin @(negedge clk);inputReady=($urandom%4!=0);tick;end
  $finish;
 end
 initial begin #100000;$display("TIMEOUT");$finish;end
 final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
