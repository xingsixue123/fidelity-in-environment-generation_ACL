module RefModule(output readM,output[15:0]address,inout[15:0]data,input inputReady,reset_n,clk,
 output reg[15:0]num_inst,output[15:0]output_port);
localparam FETCH=0,EXEC=1,MEM=2,WB=3,HALT=4;reg[2:0]state;reg[15:0]PC,IR,dataReg;
reg[15:0]rf[0:3];integer i;
wire[3:0]opcode=IR[15:12];wire[5:0]func=IR[5:0];wire[1:0]rs=IR[11:10],rt=IR[9:8],rd=IR[7:6];
wire[15:0]imm={{8{IR[7]}},IR[7:0]};wire[15:0]rd1=rf[rs],rd2=rf[rt];
wire isR=opcode==15,is_jpr=isR&&func==25,is_jrl=isR&&func==26,is_rwd=isR&&func==27;
wire is_hlt=isR&&func==29,is_lwd=opcode==7,is_swd=opcode==8,is_jal=opcode==10;
wire is_mem=is_lwd||is_swd,is_read_mem=is_lwd||is_rwd;
reg[3:0]aluop;always @*begin
 if(isR&&func<8)aluop=func;else if(opcode==4||opcode==7||opcode==8)aluop=0;
 else if(opcode==5)aluop=3;else if(opcode==6)aluop=8;else if(opcode==0)aluop=9;
 else if(opcode==1)aluop=10;else if(opcode==2||opcode==3)aluop=11;else aluop=15;
end
wire alusrc=!(isR||opcode==0||opcode==1);wire[15:0]alub=alusrc?imm:rd2;reg[15:0]aluc;reg bcond;
always @*begin case(aluop)0:aluc=rd1+alub;1:aluc=rd1-alub;2:aluc=rd1&alub;3:aluc=rd1|alub;
 4:aluc=~rd1;5:aluc=~rd1+1'b1;6:aluc=rd1<<1;7:aluc=$signed(rd1)>>>1;8:aluc={alub[7:0],8'b0};
 9,10:aluc=rd1-alub;11,12:aluc=rd1;default:aluc=16'bz;endcase
 bcond=(aluop==9)?(aluc!=0):(aluop==10)?(aluc==0):(aluop==11)?($signed(aluc)>0):(aluop==12)?($signed(aluc)<0):0;
end
wire jump=opcode==9||opcode==10,branch=opcode<4;wire[15:0]pc1=PC+1'b1;
wire[15:0]nextpc=jump?{PC[15:12],IR[11:0]}:(is_jpr||is_jrl)?rd1:(branch&&bcond)?PC+imm:pc1;
wire wb_en=(isR&&(func<=7||is_jrl||is_rwd))||opcode==4||opcode==5||opcode==6||is_lwd||is_jal;
wire exec_direct=state==EXEC&&!is_mem&&!is_rwd;wire rf_we=wb_en&&(state==WB||exec_direct);
wire[1:0]wbaddr=is_jal?3:(isR?rd:rt);wire[15:0]wbdata=(is_lwd||is_rwd)?dataReg:(is_jal||is_jrl)?pc1:aluc;
assign readM=reset_n&&(state==FETCH||(state==MEM&&is_read_mem));
assign address=(state==MEM&&is_mem)?aluc:PC;assign data=(state==MEM&&is_swd)?rd2:16'bz;
assign output_port=(state==EXEC&&isR&&func==28)?rd1:16'bz;
always @(posedge clk or negedge reset_n)if(!reset_n)for(i=0;i<4;i=i+1)rf[i]<=0;else if(rf_we)rf[wbaddr]<=wbdata;
always @(posedge clk or negedge reset_n)if(!reset_n)begin state<=FETCH;PC<=0;num_inst<=0;IR<=0;dataReg<=0;end else case(state)
 FETCH:if(inputReady)begin IR<=data;state<=EXEC;end
 EXEC:if(is_hlt)state<=HALT;else if(is_mem||is_rwd)state<=MEM;else begin PC<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end
 MEM:if(inputReady)begin if(is_read_mem)begin dataReg<=data;state<=WB;end else begin PC<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end end
 WB:begin PC<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end default:state<=HALT;endcase
endmodule
