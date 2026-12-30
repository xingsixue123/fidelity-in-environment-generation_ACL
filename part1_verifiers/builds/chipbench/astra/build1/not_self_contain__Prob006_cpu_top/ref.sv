// Reference CPU. No candidate-supplied helper modules are used.
module RefModule(
 output wire readM, output wire [15:0] address, inout wire [15:0] data,
 input wire inputReady, input wire reset_n, input wire clk,
 output reg [15:0] num_inst, output wire [15:0] output_port);
localparam FETCH=0,EXEC=1,MEM=2,WB=3,HALT=4;
integer state,n;
reg [15:0] pc,ir,rf[0:3],loaded;
wire [3:0] op=ir[15:12];
wire [5:0] fn=ir[5:0];
wire [1:0] rs=ir[11:10],rt=ir[9:8],rd=ir[7:6];
wire [15:0] imm={{8{ir[7]}},ir[7:0]};
wire [15:0] effective=rf[rs]+imm;
reg [15:0] value,nextpc;
reg writeback;
reg [1:0] dest;
assign readM=reset_n && (state==FETCH || (state==MEM && op==7));
assign address=state==MEM?effective:pc;
assign data=(reset_n && state==MEM && op==8)?rf[rt]:16'bz;
assign output_port=(reset_n && state==EXEC && op==15 && fn==28)?rf[rs]:16'bz;
always @* begin
 value=0; nextpc=pc+16'd1; writeback=0; dest=rt;
 case(op)
 0:if(rf[rs]!=rf[rt]) nextpc=pc+imm;
 1:if(rf[rs]==rf[rt]) nextpc=pc+imm;
 2:if($signed(rf[rs])>0) nextpc=pc+imm;
 3:if($signed(rf[rs])<0) nextpc=pc+imm;
 4:begin value=rf[rs]+imm; writeback=1; end
 5:begin value=rf[rs]|imm; writeback=1; end
 6:begin value={ir[7:0],8'b0}; writeback=1; end
 7:begin value=loaded; writeback=1; end
 9:nextpc={pc[15:12],ir[11:0]};
 10:begin nextpc={pc[15:12],ir[11:0]}; value=pc+16'd1; dest=3; writeback=1; end
 15:begin
  dest=rd;
  case(fn)
   0:begin value=rf[rs]+rf[rt]; writeback=1; end
   1:begin value=rf[rs]-rf[rt]; writeback=1; end
   2:begin value=rf[rs]&rf[rt]; writeback=1; end
   3:begin value=rf[rs]|rf[rt]; writeback=1; end
   4:begin value=~rf[rs]; writeback=1; end
   5:begin value=-rf[rs]; writeback=1; end
   6:begin value=rf[rs]<<1; writeback=1; end
   7:begin value=$signed(rf[rs])>>>1; writeback=1; end
   25:nextpc=rf[rs];
   26:begin nextpc=rf[rs]; dest=rd; value=pc+16'd1; writeback=1; end
  endcase
 end
 endcase
end
always @(posedge clk or negedge reset_n) begin
 if(!reset_n) begin state<=FETCH; pc<=0; ir<=0; loaded<=0; num_inst<=0; for(n=0;n<4;n=n+1) rf[n]<=0; end
 else case(state)
  FETCH:if(inputReady) begin ir<=data; state<=EXEC; end
  EXEC:begin
   if(op==7 || op==8) state<=MEM;
   else begin
    if(writeback) rf[dest]<=value;
    pc<=nextpc; num_inst<=num_inst+1'b1;
    state<=(op==15 && fn==29)?HALT:FETCH;
   end
  end
  MEM:if(inputReady) begin if(op==7) loaded<=data; state<=WB; end
  WB:begin if(writeback) rf[dest]<=value; pc<=nextpc; num_inst<=num_inst+1'b1; state<=FETCH; end
 endcase
end
endmodule
