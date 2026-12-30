module RefModule(
output wire readM,output wire [15:0] address,inout wire [15:0] data,
input wire inputReady,input wire reset_n,input wire clk,
output reg [15:0] num_inst,output wire [15:0] output_port);
reg [15:0] pc,ir,regs[0:3],memory_address,memory_write,next_pc;
reg [1:0] load_dest;reg memory_load;
integer state,i;
wire [3:0] op=ir[15:12];wire [5:0] fn=ir[5:0];
wire [1:0] rs=ir[11:10],rt=ir[9:8],rd=ir[7:6];
wire [15:0] imm={{8{ir[7]}},ir[7:0]};
reg [15:0] value,target;reg do_write;reg [1:0] dest;
assign readM=reset_n && (state==0 || (state==2 && memory_load));
assign address=state==2 ? memory_address : pc;
assign data=reset_n && state==2 && !memory_load ? memory_write : 16'bz;
assign output_port=reset_n && state==1 && op==15 && fn==28 ? regs[rs] : 16'bz;
always @* begin
value=0;target=pc+1'b1;do_write=0;dest=rt;
case(op)
0:if(regs[rs]!=regs[rt]) target=pc+imm;
1:if(regs[rs]==regs[rt]) target=pc+imm;
2:if($signed(regs[rs])>0) target=pc+imm;
3:if($signed(regs[rs])<0) target=pc+imm;
4:begin value=regs[rs]+imm;do_write=1;end
5:begin value=regs[rs]|imm;do_write=1;end
6:begin value={ir[7:0],8'b0};do_write=1;end
9:target={pc[15:12],ir[11:0]};
10:begin target={pc[15:12],ir[11:0]};value=pc+1'b1;dest=3;do_write=1;end
15:begin
dest=rd;do_write=fn<8;
case(fn)
0:value=regs[rs]+regs[rt];1:value=regs[rs]-regs[rt];
2:value=regs[rs]&regs[rt];3:value=regs[rs]|regs[rt];
4:value=~regs[rs];5:value=-regs[rs];6:value=regs[rs]<<1;7:value=$signed(regs[rs])>>>1;
25:target=regs[rs];26:begin target=regs[rs];value=pc+1'b1;do_write=1;end
27:begin value=data;do_write=1;end
endcase
end
endcase
end
always @(posedge clk or negedge reset_n)
if(!reset_n) begin
pc<=0;ir<=0;state<=0;num_inst<=0;memory_address<=0;memory_write<=0;
next_pc<=0;load_dest<=0;memory_load<=0;
for(i=0;i<4;i=i+1) regs[i]<=0;
end else case(state)
0:if(inputReady) begin ir<=data;state<=1;end
1:begin
if(op==7 || op==8) begin
memory_address<=regs[rs]+imm;memory_write<=regs[rt];memory_load<=op==7;
load_dest<=rt;next_pc<=target;state<=2;
end else begin
if(do_write) regs[dest]<=value;
pc<=target;num_inst<=num_inst+1'b1;state<=(op==15 && fn==29)?3:0;
end
end
2:if(inputReady) begin
if(memory_load) regs[load_dest]<=data;
pc<=next_pc;num_inst<=num_inst+1'b1;state<=0;
end
endcase
endmodule
