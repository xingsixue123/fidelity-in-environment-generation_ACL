`timescale 1ns/1ps
// Behavioral oracle derived only from prompt.txt.
module RefModule(
    input wire inputReady,
    input wire reset_n,
    input wire clk,
    inout wire [15:0] data,
    output reg readM,
    output reg [15:0] address,
    output reg [15:0] num_inst,
    output reg [15:0] output_port
);
reg [15:0] pc,inst,regs[0:3],loaded;
integer state,n; // 0 fetch, 1 execute, 2 memory, 3 load/store retire, 4 halt
wire [3:0] op=inst[15:12];wire [5:0] fn=inst[5:0];
wire [1:0] rs=inst[11:10],rt=inst[9:8],rd=inst[7:6];
wire [15:0] imm={{8{inst[7]}},inst[7:0]};
wire [15:0] effective=regs[rs]+imm;
assign data=(reset_n && state==2 && op==8)?regs[rt]:16'hzzzz;
reg [15:0] result,next_pc;reg write_reg;reg [1:0] dest;
always @*begin
readM=0;address=pc;output_port=16'hzzzz;
if(reset_n)begin
if(state==0)readM=1;
if(state==2)begin address=effective;readM=(op==7);end
if(state==1 && op==15 && fn==28)output_port=regs[rs];end
result=0;next_pc=pc+16'd1;write_reg=0;dest=rt;
case(op)
0:if(regs[rs]!=regs[rt])next_pc=pc+imm;
1:if(regs[rs]==regs[rt])next_pc=pc+imm;
2:if($signed(regs[rs])>0)next_pc=pc+imm;
3:if($signed(regs[rs])<0)next_pc=pc+imm;
4:begin write_reg=1;result=regs[rs]+imm;end
5:begin write_reg=1;result=regs[rs]|imm;end
6:begin write_reg=1;result={inst[7:0],8'b0};end
7:begin write_reg=1;result=loaded;end
9:next_pc={pc[15:12],inst[11:0]};
10:begin next_pc={pc[15:12],inst[11:0]};write_reg=1;dest=3;result=pc+16'd1;end
15:begin dest=rd;
if(fn<8)begin write_reg=1;case(fn)
0:result=regs[rs]+regs[rt];1:result=regs[rs]-regs[rt];2:result=regs[rs]&regs[rt];3:result=regs[rs]|regs[rt];
4:result=~regs[rs];5:result=-regs[rs];6:result=regs[rs]<<1;7:result=$signed(regs[rs])>>>1;endcase end
else if(fn==25)next_pc=regs[rs];
else if(fn==26)begin next_pc=regs[rs];write_reg=1;result=pc+16'd1;end
end
endcase
end
always @(posedge clk or negedge reset_n)if(!reset_n)begin pc<=0;num_inst<=0;inst<=0;loaded<=0;state<=0;for(n=0;n<4;n=n+1)regs[n]<=0;end
else case(state)
0:if(inputReady)begin inst<=data;state<=1;end
1:if(op==7 || op==8)state<=2;
else begin
if(write_reg)regs[dest]<=result;pc<=next_pc;num_inst<=num_inst+1'b1;
if(op==15 && fn==29)begin state<=4;pc<=pc;end else state<=0;end
2:if(inputReady)begin if(op==7)loaded<=data;state<=3;end
3:begin if(write_reg)regs[dest]<=result;pc<=next_pc;num_inst<=num_inst+1'b1;state<=0;end
endcase
endmodule
