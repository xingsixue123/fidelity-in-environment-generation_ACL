// Cycle-accurate behavioral CPU oracle. See DECISIONS.md for disputed cases.
module RefModule(output readM,output [15:0] address,inout [15:0] data,
 input inputReady,reset_n,clk,output reg [15:0] num_inst,output [15:0] output_port);
 localparam FETCH=0,EXEC=1,MEM=2,WB=3,HALT=4;
 integer state,idx;reg [15:0] pc,inst,load_data,registers[0:3];
 wire [3:0] op=inst[15:12];wire [5:0] func=inst[5:0];
 wire [1:0] rs=inst[11:10],rt=inst[9:8],rd=inst[7:6];
 wire [15:0] a=registers[rs],b=registers[rt],imm={{8{inst[7]}},inst[7:0]};
 wire load=op==7, store=op==8, read_port=op==15 && func==27;
 reg [15:0] value,nextpc;reg write_register;reg [1:0] destination;
 always @* begin
 value=0;nextpc=pc+16'd1;write_register=0;destination=rt;
 case(op)
 0:if(a!=b) nextpc=pc+imm;
 1:if(a==b) nextpc=pc+imm;
 2:if($signed(a)>0) nextpc=pc+imm;
 3:if($signed(a)<0) nextpc=pc+imm;
 4:begin value=a+imm;write_register=1;end
 5:begin value=a|imm;write_register=1;end
 6:begin value={inst[7:0],8'b0};write_register=1;end
 7:begin value=load_data;write_register=1;end
 9:nextpc={pc[15:12],inst[11:0]};
 10:begin nextpc={pc[15:12],inst[11:0]};value=pc+16'd1;destination=3;write_register=1;end
 15:begin destination=rd;
 case(func)
 0:begin value=a+b;write_register=1;end
 1:begin value=a-b;write_register=1;end
 2:begin value=a&b;write_register=1;end
 3:begin value=a|b;write_register=1;end
 4:begin value=~a;write_register=1;end
 5:begin value=-a;write_register=1;end
 6:begin value=a<<1;write_register=1;end
 7:begin value=$signed(a)>>>1;write_register=1;end
 25:nextpc=a;
 26:begin nextpc=a;value=pc+16'd1;write_register=1;end
 27:begin value=load_data;write_register=1;end
 endcase end
 endcase
 end
 assign readM=reset_n && (state==FETCH || (state==MEM && (load||read_port)));
 assign address=(state==MEM && (load||store)) ? a+imm : pc;
 assign data=(state==MEM && store)?b:16'bz;
 assign output_port=(state==EXEC && op==15 && func==28)?a:16'bz;
 always @(posedge clk or negedge reset_n) if(!reset_n) begin
 state<=FETCH;pc<=0;inst<=0;num_inst<=0;load_data<=0;for(idx=0;idx<4;idx=idx+1) registers[idx]<=0;
 end else case(state)
 FETCH:if(inputReady) begin inst<=data;state<=EXEC;end
 EXEC:if(op==15 && func==29) state<=HALT;
 else if(load||store||read_port) state<=MEM;
 else begin if(write_register) registers[destination]<=value;pc<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end
 MEM:if(inputReady) begin
 if(load||read_port) begin load_data<=data;state<=WB;end
 else begin pc<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end
 end
 WB:begin if(write_register) registers[destination]<=value;pc<=nextpc;num_inst<=num_inst+1'b1;state<=FETCH;end
 endcase
endmodule
