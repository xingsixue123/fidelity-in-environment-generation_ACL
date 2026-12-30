`timescale 1ns/1ps
// Behavioral oracle derived from the task specification.
module RefModule(
 input wire inputReady,
 input wire reset_n,
 input wire clk,
 output logic readM,
 output logic [16-1:0] address,
 output logic [16-1:0] num_inst,
 output logic [16-1:0] output_port,
 inout wire [15:0] data
);

reg [15:0] registers[0:3];
reg [15:0] pc, instruction;
integer phase,k;
wire [3:0] opcode=instruction[15:12];
wire [5:0] fn=instruction[5:0];
wire [1:0] rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];
wire [15:0] immediate={{8{instruction[7]}},instruction[7:0]};
reg [15:0] result,next_pc;
reg write_register; reg [1:0] destination;
wire memory_instruction=(opcode==7 || opcode==8);
wire [15:0] memory_address=registers[rs]+immediate;
always @* begin
 readM=reset_n&&((phase==0)||(phase==2&&opcode==7));
 address=(phase==2)?memory_address:pc;
 output_port=(phase==1&&opcode==15&&fn==28)?registers[rs]:16'bz;
 result=0; next_pc=pc+16'd1; write_register=0; destination=rt;
 case(opcode)
  0:if(registers[rs]!=registers[rt]) next_pc=pc+immediate;
  1:if(registers[rs]==registers[rt]) next_pc=pc+immediate;
  2:if($signed(registers[rs])>0) next_pc=pc+immediate;
  3:if($signed(registers[rs])<0) next_pc=pc+immediate;
  4:begin result=registers[rs]+immediate; write_register=1; end
  5:begin result=registers[rs]|immediate; write_register=1; end
  6:begin result={instruction[7:0],8'b0}; write_register=1; end
  7:begin result=data; write_register=1; end
  9:next_pc={pc[15:12],instruction[11:0]};
  10:begin result=pc+16'd1; destination=3; write_register=1; next_pc={pc[15:12],instruction[11:0]}; end
  15:begin
   destination=rd;
   if(fn<=7) write_register=1;
   case(fn)
    0:result=registers[rs]+registers[rt];
    1:result=registers[rs]-registers[rt];
    2:result=registers[rs]&registers[rt];
    3:result=registers[rs]|registers[rt];
    4:result=~registers[rs];
    5:result=-registers[rs];
    6:result=registers[rs]<<1;
    7:result=$signed(registers[rs])>>>1;
    25:next_pc=registers[rs];
    26:begin next_pc=registers[rs]; result=pc+16'd1; write_register=1; end
    27:begin result=data; write_register=1; end
   endcase
  end
 endcase
end
assign data=(phase==2&&opcode==8)?registers[rt]:16'bz;
always @(posedge clk or negedge reset_n)
 if(!reset_n) begin
  pc<=0; instruction<=0; phase<=0; num_inst<=0;
  for(k=0;k<4;k=k+1) registers[k]<=0;
 end else case(phase)
  0:if(inputReady) begin instruction<=data; phase<=1; end
  1:if(opcode==15&&fn==29) phase<=3;
    else if(memory_instruction) phase<=2;
    else begin
     if(write_register) registers[destination]<=result;
     pc<=next_pc; num_inst<=num_inst+1'b1; phase<=0;
    end
  2:if(inputReady) begin
   if(write_register) registers[destination]<=result;
   pc<=next_pc; num_inst<=num_inst+1'b1; phase<=0;
  end
 endcase

endmodule
