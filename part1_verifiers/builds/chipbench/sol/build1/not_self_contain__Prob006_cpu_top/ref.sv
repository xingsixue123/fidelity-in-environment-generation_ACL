module RefModule (input clk, input reset_n, input inputReady, inout [15:0] data, output wire readM, output wire [15:0] address, output reg [15:0] num_inst, output wire [15:0] output_port);

reg [15:0] pc,inst;
reg [15:0] rf[0:3];
reg [1:0] state;
reg  halted;
wire [3:0] op=inst[15:12];
wire [1:0] rs=inst[11:10],rt=inst[9:8],rd=inst[7:6];
wire [5:0] func=inst[5:0];
wire [15:0] imm={{8{inst[7]}},inst[7:0]};
wire [15:0] a=rf[rs],b=rf[rt];
wire [15:0] ea=a+imm;
reg [15:0] calc,nextpc;
reg [1:0] dest;
reg  regwrite;
integer j;
assign readM=reset_n&&!halted&&(state==0||(state==2&&op==7));
assign address=state==2?ea:pc;
assign output_port=reset_n&&state==1&&op==15&&func==28?a:16'bz;
assign data=reset_n&&state==2&&op==8?b:16'bz;
always @* begin
 calc=0;nextpc=pc+1;dest=rt;regwrite=0;
 case(op)
 15:begin
  dest=rd;
  case(func)
   0:begin calc=a+b;regwrite=1;end
   1:begin calc=a-b;regwrite=1;end
   2:begin calc=a&b;regwrite=1;end
   3:begin calc=a|b;regwrite=1;end
   4:begin calc=~a;regwrite=1;end
   5:begin calc=-a;regwrite=1;end
   6:begin calc=a<<1;regwrite=1;end
   7:begin calc=$signed(a)>>>1;regwrite=1;end
   25:nextpc=a;
   26:begin nextpc=a;calc=pc+1;regwrite=1;end
   27:begin calc=data;regwrite=1;end
  endcase
 end
 4:begin calc=a+imm;regwrite=1;end
 5:begin calc=a|imm;regwrite=1;end
 6:begin calc={inst[7:0],8'b0};regwrite=1;end
 7:begin calc=ea;regwrite=1;end
 0:if(a!=b) nextpc=pc+imm;
 1:if(a==b) nextpc=pc+imm;
 2:if($signed(a)>0) nextpc=pc+imm;
 3:if($signed(a)<0) nextpc=pc+imm;
 9:nextpc={pc[15:12],inst[11:0]};
 10:nextpc={pc[15:12],inst[11:0]};
 endcase
end
always @(posedge clk or negedge reset_n) begin
 if(!reset_n) begin
  pc<=0;inst<=0;num_inst<=0;state<=0;halted<=0;
  for(j=0;j<4;j=j+1) rf[j]<=0;
 end else if(!halted) case(state)
 0:if(inputReady) begin inst<=data;state<=1;end
 1:begin
   if(op==7||op==8) state<=2;
   else begin
    if(regwrite) rf[dest]<=calc;
    if(op==10) rf[3]<=pc+1;
    pc<=nextpc;num_inst<=num_inst+1;state<=0;
    if(op==15&&func==29) halted<=1;
   end
  end
 2:if(inputReady) begin
   if(op==7) rf[rt]<=data;
   pc<=pc+1;num_inst<=num_inst+1;state<=0;
  end
 endcase
end
endmodule
