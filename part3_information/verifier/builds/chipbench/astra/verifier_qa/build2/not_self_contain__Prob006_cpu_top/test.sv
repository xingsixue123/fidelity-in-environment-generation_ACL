`timescale 1ns/1ps
module tb;
reg clk=0,reset_n=0,inputReady=0;
wire readM_ref,readM_dut;
wire [15:0] address_ref,address_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut;
tri [15:0] data;
reg [15:0] memory_data=16'bz;
reg [15:0] memory [0:255];
integer errors=0,samples=0,i,j,cycle=0;
reg [31:0] rng=32'h715f29a3;
assign data=memory_data;
always #5 clk=~clk;
RefModule reference(.readM(readM_ref),.address(address_ref),.data(data),.inputReady(inputReady),
 .reset_n(reset_n),.clk(clk),.num_inst(num_inst_ref),.output_port(output_port_ref));
TopModule dut(.readM(readM_dut),.address(address_dut),.data(data),.inputReady(inputReady),
 .reset_n(reset_n),.clk(clk),.num_inst(num_inst_dut),.output_port(output_port_dut));
function automatic [31:0] random_word;
 begin rng=rng^(rng<<13); rng=rng^(rng>>17); rng=rng^(rng<<5); random_word=rng; end
endfunction
function automatic same(input [48:0] expected,actual);
 integer b;
 begin same=1; for(b=0;b<49;b=b+1) if(expected[b]!==1'bx && expected[b]!==actual[b]) same=0; end
endfunction
task check;
 begin
  samples=samples+1;
  if(!same({readM_ref,address_ref,num_inst_ref,output_port_ref},
           {readM_dut,address_dut,num_inst_dut,output_port_dut})) begin
   errors=errors+1;
   if(errors<=5) $display("CPU mismatch at %0t: address %h/%h, read %b/%b, count %h/%h, port %h/%h",
    $time,address_ref,address_dut,readM_ref,readM_dut,num_inst_ref,num_inst_dut,output_port_ref,output_port_dut);
  end
 end
endtask
always @(posedge clk or negedge clk) begin #1; check; end
// One shared memory responds to reference fetches, falling back to DUT-only requests.
always @(negedge clk) begin
 cycle=cycle+1;
 if(!reset_n) begin inputReady=0; memory_data=16'bz; end
 else if(readM_ref===1'b1 || readM_dut===1'b1) begin
  inputReady=(random_word()%4!=0) && (cycle%29<24);
  if(readM_ref===1'b1) memory_data=memory[address_ref[7:0]];
  else memory_data=memory[address_dut[7:0]];
 end else begin inputReady=0; memory_data=16'bz; end
end
function automatic [15:0] imm_inst(input [3:0] op,input [1:0] rs,rt,input [7:0] imm);
 imm_inst={op,rs,rt,imm};
endfunction
function automatic [15:0] reg_inst(input [1:0] rs,rt,rd,input [5:0] func);
 reg_inst={4'hf,rs,rt,rd,func};
endfunction
initial begin
 reset_n=1; #1; reset_n=0;
 for(i=0;i<256;i=i+1) memory[i]=16'h90ff;
 memory[0]=imm_inst(4,0,0,5);
 memory[1]=imm_inst(4,0,1,3);
 memory[2]=reg_inst(0,1,2,0);
 memory[3]=reg_inst(2,0,0,28);
 memory[4]=reg_inst(2,0,3,1);
 memory[5]=imm_inst(1,1,3,2); // taken, PC+imm (not PC+1+imm)
 memory[6]=imm_inst(4,0,0,99);
 memory[7]=imm_inst(6,0,0,8'h80);
 memory[8]=imm_inst(5,0,0,8'h81); // sign extension matters
 memory[9]=reg_inst(0,0,0,28);
 memory[10]=reg_inst(0,1,2,3);
 memory[11]=reg_inst(2,0,0,28);
 memory[12]=imm_inst(1,1,0,2); // not taken
 memory[13]=imm_inst(4,1,1,8'hff);
 memory[14]=reg_inst(1,0,0,28);
 memory[15]=16'h9012;
 memory[16]=imm_inst(4,0,0,77);
 memory[17]=reg_inst(0,0,0,28);
 // A backwards jump loop with BEQ termination and visible progress.
 memory[18]=imm_inst(6,0,0,0);
 memory[19]=imm_inst(4,0,1,4);
 memory[20]=imm_inst(4,0,0,1);
 memory[21]=reg_inst(0,0,0,28);
 memory[22]=imm_inst(1,0,1,2);
 memory[23]=16'h9014;
 for(i=24;i<120;i=i+3) begin
  memory[i]=imm_inst((i%2)?4:6,i%4,(i+1)%4,(i*17)&8'hb7);
  case((i/3)%3)
   0:memory[i+1]=reg_inst((i+1)%4,(i+2)%4,(i+3)%4,0);
   1:memory[i+1]=reg_inst((i+1)%4,(i+2)%4,(i+3)%4,1);
   2:memory[i+1]=reg_inst((i+1)%4,(i+2)%4,(i+3)%4,3);
  endcase
  memory[i+2]=reg_inst((i+3)%4,0,0,28);
 end
 // BEQ with a negative displacement is taken once, then falls through.
 memory[120]=imm_inst(6,0,0,0);
 memory[121]=imm_inst(4,0,1,1);
 memory[122]=imm_inst(4,0,0,1);
 memory[123]=reg_inst(0,0,0,28);
 memory[124]=imm_inst(1,0,1,8'hfe);
 memory[125]=16'h907d; // endless JMP, no HLT or memory instructions
 #2; check;
 repeat(3) @(negedge clk); #2; reset_n=1; #1; check;
 repeat(1800) @(negedge clk);
 #2; reset_n=0; #1; check;
 repeat(3) @(negedge clk); #2; reset_n=1;
 repeat(1800) @(negedge clk); #2; $finish;
end
final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
