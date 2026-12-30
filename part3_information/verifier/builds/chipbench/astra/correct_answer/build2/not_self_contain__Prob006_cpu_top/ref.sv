`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire inputReady,
    input wire reset_n,
    input wire clk,
    output logic readM,
    output logic [15:0] address,
    output logic [15:0] num_inst,
    output logic [15:0] output_port,
    inout wire [15:0] data
);

localparam FETCH=0,EXECUTE=1,MEMORY=2,HALTED=3;
integer state,idx;
reg [15:0] pc,ir;
reg [15:0] registers[0:3];
wire [3:0] op=ir[15:12];
wire [5:0] fn=ir[5:0];
wire [1:0] rs=ir[11:10],rt=ir[9:8],rd=ir[7:6];
wire [15:0] a=registers[rs],b=registers[rt],imm={{8{ir[7]}},ir[7:0]};
wire [15:0] memory_address=a+imm;
reg [15:0] result,next_pc;
reg writeback;
reg [1:0] destination;
assign readM=reset_n && (state==FETCH || (state==MEMORY && op==7));
assign address=state==MEMORY?memory_address:pc;
assign data=(state==MEMORY && op==8)?b:16'bz;
assign output_port=(state==EXECUTE && op==15 && fn==28)?a:16'bz;
always @* begin
 next_pc=pc+16'd1;result=0;writeback=0;destination=rt;
 case(op)
  0:if(a!=b)next_pc=pc+imm;
  1:if(a==b)next_pc=pc+imm;
  // The explicitly supplied ALU compares its unsigned C output against zero.
  2:if(a>16'd0)next_pc=pc+imm;
  3:begin end
  4:begin result=a+imm;writeback=1;end
  5:begin result=a|imm;writeback=1;end
  6:begin result={ir[7:0],8'b0};writeback=1;end
  7:begin result=data;writeback=1;end
  9:next_pc={pc[15:12],ir[11:0]};
  10:begin next_pc={pc[15:12],ir[11:0]};destination=3;result=pc+16'd1;writeback=1;end
  15:begin
   destination=rd;
   if(fn<8)writeback=1;
   case(fn)
    0:result=a+b;1:result=a-b;2:result=a&b;3:result=a|b;
    4:result=~a;5:result=-a;6:result=a<<1;7:result=$signed(a)>>>1;
    25:next_pc=a;
    26:begin next_pc=a;result=pc+16'd1;writeback=1;end
   endcase
  end
 endcase
end
always @(posedge clk or negedge reset_n)begin
 if(!reset_n)begin
  state<=FETCH;pc<=0;ir<=0;num_inst<=0;
  for(idx=0;idx<4;idx=idx+1)registers[idx]<=0;
 end else case(state)
  FETCH:if(inputReady)begin ir<=data;state<=EXECUTE;end
  EXECUTE:if(op==15 && fn==29)state<=HALTED;
   else if(op==7 || op==8)state<=MEMORY;
   else begin
    if(writeback)registers[destination]<=result;
    pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;
   end
  MEMORY:if(inputReady)begin
   if(writeback)registers[destination]<=result;
   pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;
  end
 endcase
end

endmodule
