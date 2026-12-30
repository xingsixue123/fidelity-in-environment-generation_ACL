`timescale 1ns/1ps
module RefModule(output wire readM,output wire [15:0] address,inout wire [15:0] data,
 input wire inputReady,reset_n,clk,output reg [15:0] num_inst,output wire [15:0] output_port);
 localparam FETCH=0,EXECUTE=1,MEMORY=2,WRITEBACK=3,HALTED=4;
 integer state,n;
 reg [15:0] pc,instruction,load_value;
 reg [15:0] registers[0:3];
 wire [3:0] opcode=instruction[15:12];
 wire [5:0] func=instruction[5:0];
 wire [1:0] rs=instruction[11:10],rt=instruction[9:8],rd=instruction[7:6];
 wire [15:0] imm={{8{instruction[7]}},instruction[7:0]};
 wire [15:0] a=registers[rs],b=registers[rt];
 wire is_load=opcode==7,is_store=opcode==8,is_input=opcode==15&&func==27;
 reg [15:0] answer,next_pc;
 reg write_register;
 reg [1:0] destination;
 always @* begin
  answer=0;next_pc=pc+16'd1;write_register=0;destination=rt;
  case(opcode)
   0:if(a!=b)next_pc=pc+imm;
   1:if(a==b)next_pc=pc+imm;
   // The provided ALU declares its result unsigned: BGZ tests nonzero; BLZ never takes.
   2:if(a>16'd0)next_pc=pc+imm;
   3:next_pc=pc+16'd1;
   4:begin answer=a+imm;write_register=1;end
   5:begin answer=a|imm;write_register=1;end
   6:begin answer={instruction[7:0],8'b0};write_register=1;end
   7:begin answer=load_value;write_register=1;end
   9:next_pc={pc[15:12],instruction[11:0]};
   10:begin next_pc={pc[15:12],instruction[11:0]};answer=pc+16'd1;destination=3;write_register=1;end
   15:begin
    destination=rd;
    if(func<8)begin
     write_register=1;
     case(func)
      0:answer=a+b;1:answer=a-b;2:answer=a&b;3:answer=a|b;
      4:answer=~a;5:answer=-a;6:answer=a<<1;7:answer=$signed(a)>>>1;
     endcase
    end
    if(func==25)next_pc=a;
    if(func==26)begin next_pc=a;answer=pc+16'd1;write_register=1;end
    if(func==27)begin answer=load_value;write_register=1;end
   end
  endcase
 end
 assign readM=reset_n&&((state==FETCH)||((state==MEMORY)&&(is_load||is_input)));
 assign address=(state==MEMORY&&(is_load||is_store))?a+imm:pc;
 assign data=(state==MEMORY&&is_store)?b:16'bz;
 assign output_port=(state==EXECUTE&&opcode==15&&func==28)?a:16'bz;
 always @(posedge clk or negedge reset_n)
  if(!reset_n)begin
   state<=FETCH;pc<=0;instruction<=0;load_value<=0;num_inst<=0;
   for(n=0;n<4;n=n+1)registers[n]<=0;
  end else case(state)
   FETCH:if(inputReady)begin instruction<=data;state<=EXECUTE;end
   EXECUTE:begin
    if(opcode==15&&func==29)state<=HALTED;
    else if(is_load||is_store||is_input)state<=MEMORY;
    else begin
     if(write_register)registers[destination]<=answer;
     pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;
    end
   end
   MEMORY:if(inputReady)begin
    if(is_load||is_input)begin load_value<=data;state<=WRITEBACK;end
    else begin pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
   end
   WRITEBACK:begin registers[destination]<=answer;pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
  endcase
endmodule
