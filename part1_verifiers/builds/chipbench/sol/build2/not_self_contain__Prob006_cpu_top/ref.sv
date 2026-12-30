module RefModule(input inputReady, reset_n, clk, inout wire [15:0] data, output wire readM, output wire [15:0] address, output reg [15:0] num_inst, output wire [15:0] output_port);
reg [1:0] state; // fetch, execute, memory, halt
reg [15:0] pc,inst;
reg [15:0] rf[0:3];
integer i;
wire [3:0] op=inst[15:12];
wire [1:0] rs=inst[11:10],rt=inst[9:8],rd=inst[7:6];
wire [5:0] fn=inst[5:0];
wire [15:0] imm={{8{inst[7]}},inst[7:0]},a=rf[rs],b=rf[rt];
reg [15:0] nextpc,value;
reg [1:0] dest;
reg write_en;
assign readM=reset_n && (state==0 || (state==2 && op==7));
assign address=state==2?a+imm:pc;
assign data=(state==2 && op==8)?b:16'bz;
assign output_port=(state==1 && op==15 && fn==28)?a:16'bz;
always @* begin
 nextpc=pc+16'd1;value=0;dest=rt;write_en=0;
 case(op)
 0:if(a!=b) nextpc=pc+imm;
 1:if(a==b) nextpc=pc+imm;
 2:if($signed(a)>0) nextpc=pc+imm;
 3:if($signed(a)<0) nextpc=pc+imm;
 4:begin value=a+imm;write_en=1;end
 5:begin value=a|imm;write_en=1;end
 6:begin value={inst[7:0],8'b0};write_en=1;end
 9,10:nextpc={pc[15:12],inst[11:0]};
 15:case(fn)
 0,1,2,3,4,5,6,7:begin
   dest=rd;write_en=1;
   case(fn)
   0:value=a+b;
   1:value=a-b;
   2:value=a&b;
   3:value=a|b;
   4:value=~a;
   5:value=-a;
   6:value=a<<1;
   7:value=$signed(a)>>>1;
   endcase
  end
 25,26:nextpc=a;
 endcase
 endcase
end
always @(posedge clk or negedge reset_n) if(!reset_n) begin
 state<=0;pc<=0;inst<=0;num_inst<=0;
 for(i=0;i<4;i=i+1) rf[i]<=0;
end else case(state)
 0:if(inputReady) begin inst<=data;state<=1;end
 1:if(op==7||op==8) state<=2;
   else if(op==15&&fn==29) state<=3;
   else begin
    if(write_en) rf[dest]<=value;
    if(op==10) rf[3]<=pc+16'd1;
    if(op==15&&fn==26) rf[rd]<=pc+16'd1;
    pc<=nextpc;num_inst<=num_inst+16'd1;state<=0;
   end
 2:if(inputReady) begin
   if(op==7) rf[rt]<=data;
   pc<=pc+16'd1;num_inst<=num_inst+16'd1;state<=0;
 end
 3:state<=3;
endcase
endmodule
