module RefModule(readM,address,data,inputReady,reset_n,clk,num_inst,output_port);
output wire readM;
output wire [15:0] address;
inout wire [15:0] data;
input wire inputReady;
input wire reset_n;
input wire clk;
output reg [15:0] num_inst;
output wire [15:0] output_port;
reg [15:0] pc,instr,dataReg,regs[0:3];reg [1:0] state;reg [15:0] addr_mem;reg halted;wire [3:0] op=instr[15:12];wire [1:0] rs=instr[11:10],rt=instr[9:8],rd=instr[7:6];wire [5:0] fn=instr[5:0];wire signed [15:0] sx={{8{instr[7]}},instr[7:0]};wire signed [15:0] va=regs[rs],vb=regs[rt];assign readM=reset_n&&!halted&&(state==0||state==2&&op==7);assign address=state==2?addr_mem:pc;assign data=state==2&&op==8?regs[rt]:16'hzzzz;assign output_port=reset_n&&state==1&&op==15&&fn==28?regs[rs]:16'hzzzz;integer j;always @(posedge clk or negedge reset_n)if(!reset_n)begin pc<=0;instr<=0;dataReg<=0;num_inst<=0;state<=0;halted<=0;addr_mem<=0;for(j=0;j<4;j=j+1)regs[j]<=0;end else if(!halted)begin case(state) 0:if(inputReady)begin instr<=data;state<=1;end 1:begin if(op==7||op==8)begin addr_mem<=va+sx;state<=2;end else begin num_inst<=num_inst+1'b1;pc<=pc+1'b1;state<=0;case(op) 0:if(va!=vb)pc<=pc+sx;1:if(va==vb)pc<=pc+sx;2:if(va>0)pc<=pc+sx;3:if(va<0)pc<=pc+sx;4:regs[rt]<=va+sx;5:regs[rt]<=va|sx;6:regs[rt]<={instr[7:0],8'b0};9:pc<={pc[15:12],instr[11:0]};10:begin regs[3]<=pc+1'b1;pc<={pc[15:12],instr[11:0]};end 15:case(fn)0:regs[rd]<=va+vb;1:regs[rd]<=va-vb;2:regs[rd]<=va&vb;3:regs[rd]<=va|vb;4:regs[rd]<=~va;5:regs[rd]<=-va;6:regs[rd]<=va<<1;7:regs[rd]<=$signed(va)>>>1;25:pc<=va;26:begin regs[rd]<=pc+1'b1;pc<=va;end 27:regs[rd]<=data;29:halted<=1;endcase endcase end end 2:if(inputReady)begin if(op==7)dataReg<=data;state<=3;end 3:begin if(op==7)regs[rt]<=dataReg;pc<=pc+1'b1;num_inst<=num_inst+1'b1;state<=0;end endcase end
endmodule
