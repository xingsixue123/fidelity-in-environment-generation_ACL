module RefModule #(parameter REF_FAST_LOAD=0)(input inputReady,reset_n,clk,output readM,output [15:0] address,
inout [15:0] data,output reg [15:0] num_inst,output [15:0] output_port);
localparam FETCH=0,EXEC=1,MEM=2,WB=3,HALT=4;
integer state,ix;
reg [15:0] pc,ir,loaded;
reg [15:0] registers[0:3];
wire [3:0] op=ir[15:12];wire [5:0] fn=ir[5:0];
wire [1:0] rs=ir[11:10],rt=ir[9:8],rd=ir[7:6];
wire [15:0] a=registers[rs],b=registers[rt];
wire [15:0] imm={{8{ir[7]}},ir[7:0]};
wire load=op==7,store=op==8,rwd=(op==15 && fn==27);
reg [15:0] value,next_pc;reg writeback;reg [1:0] dest;
always @*begin
 value=0;next_pc=pc+1'b1;writeback=0;dest=rt;
 case(op)
 0:if(a!=b)next_pc=pc+imm;
 1:if(a==b)next_pc=pc+imm;
 // Match the unsigned comparisons in the supplied ALU's C/bcond expressions.
 2:if(a>0)next_pc=pc+imm;
 3:next_pc=pc+1'b1;
 4:begin value=a+imm;writeback=1;end
 5:begin value=a|imm;writeback=1;end
 6:begin value={ir[7:0],8'b0};writeback=1;end
 7:begin value=loaded;writeback=1;end
 9:next_pc={pc[15:12],ir[11:0]};
 10:begin next_pc={pc[15:12],ir[11:0]};value=pc+1'b1;dest=3;writeback=1;end
 15:begin
 dest=rd;writeback=(fn<8 || fn==26 || fn==27);
 case(fn)
 0:value=a+b;1:value=a-b;2:value=a&b;3:value=a|b;4:value=~a;5:value=-a;6:value=a<<1;7:value=$signed(a)>>>1;
 25:next_pc=a;
 26:begin next_pc=a;value=pc+1'b1;end
 27:value=loaded;
 endcase
 end
 endcase
end
assign readM=reset_n && (state==FETCH || (state==MEM && (load||rwd)));
assign address=(state==MEM && (load||store))?a+imm:pc;
assign data=(state==MEM && store)?b:16'bz;
assign output_port=(state==EXEC && op==15 && fn==28)?a:16'bz;
always @(posedge clk or negedge reset_n)begin
 if(!reset_n)begin state<=FETCH;pc<=0;ir<=0;loaded<=0;num_inst<=0;for(ix=0;ix<4;ix=ix+1)registers[ix]<=0;end
 else case(state)
 FETCH:if(inputReady)begin ir<=data;state<=EXEC;end
 EXEC:if(op==15 && fn==29)state<=HALT;
 else if(load||store||rwd)state<=MEM;
 else begin if(writeback)registers[dest]<=value;pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
 MEM:if(inputReady)begin
 if(load||rwd)begin
 if(REF_FAST_LOAD)begin registers[dest]<=data;pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
 else begin loaded<=data;state<=WB;end
 end
 else begin pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
 end
 WB:begin if(writeback)registers[dest]<=value;pc<=next_pc;num_inst<=num_inst+1'b1;state<=FETCH;end
 endcase
end
endmodule
