// Behavioral oracle. Interpretation choices are recorded in DECISIONS.md.
module RefModule(
    input inputReady,
    input reset_n,
    input clk,
    inout [15:0] data,
    output reg readM,
    output reg [15:0] address,
    output reg [15:0] num_inst,
    output reg [15:0] output_port
);
reg [15:0] registers[0:3];reg [15:0] pc,insn;integer state,k;
 wire [3:0] op=insn[15:12];wire [5:0] fn=insn[5:0];
 wire [1:0] rs=insn[11:10],rt=insn[9:8],rd=insn[7:6];
 wire [15:0] a=registers[rs],b=registers[rt],imm={{8{insn[7]}},insn[7:0]};
 wire memory_op=(op==7||op==8);wire [15:0] mem_address=a+imm;
 reg [15:0] value,next_pc;reg writes;reg [1:0] dest;
 assign data=(state==2&&op==8)?b:16'bz;
 always @* begin
 readM=reset_n&&(state==0||(state==2&&op==7));address=state==2?mem_address:pc;
 output_port=(state==1&&op==15&&fn==28)?a:16'bz;
 value=0;writes=0;dest=rt;next_pc=pc+16'd1;
 case(op)
 0:if(a!=b)next_pc=pc+imm;
 1:if(a==b)next_pc=pc+imm;
 2:if(a>0)next_pc=pc+imm;
 3:begin end // Provided ALU's C is unsigned; see DECISIONS.md.
 4:begin writes=1;value=a+imm;end
 5:begin writes=1;value=a|imm;end
 6:begin writes=1;value={insn[7:0],8'd0};end
 7:begin writes=1;value=data;end
 9:next_pc={pc[15:12],insn[11:0]};
 10:begin writes=1;dest=3;value=pc+16'd1;next_pc={pc[15:12],insn[11:0]};end
 15:begin dest=rd;case(fn)
 0:begin writes=1;value=a+b;end 1:begin writes=1;value=a-b;end
 2:begin writes=1;value=a&b;end 3:begin writes=1;value=a|b;end
 4:begin writes=1;value=~a;end 5:begin writes=1;value=-a;end
 6:begin writes=1;value=a<<1;end 7:begin writes=1;value=$signed(a)>>>1;end
 25:next_pc=a;26:begin writes=1;value=pc+16'd1;next_pc=a;end
 endcase end endcase end
 always @(posedge clk or negedge reset_n)if(!reset_n)begin state<=0;pc<=0;insn<=0;num_inst<=0;for(k=0;k<4;k=k+1)registers[k]<=0;end
 else case(state)
 0:if(inputReady)begin insn<=data;state<=1;end
 1:if(op==15&&fn==29)state<=3;else if(memory_op)state<=2;else begin
 if(writes)registers[dest]<=value;pc<=next_pc;num_inst<=num_inst+1'b1;state<=0;end
 2:if(inputReady)begin if(writes)registers[dest]<=value;pc<=next_pc;num_inst<=num_inst+1'b1;state<=0;end
 endcase
endmodule
