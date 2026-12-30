module RefModule(output readM,output [15:0] address,inout [15:0] data,input inputReady,reset_n,clk,
 output reg [15:0] num_inst,output [15:0] output_port);
 localparam FETCH=0,EXEC=1,MEM=2,WB=3,HALT=4;reg [2:0] state;reg [15:0] pc,ir,data_reg;reg [15:0] regs[0:3];
 wire [3:0] opcode=ir[15:12];wire [5:0] func=ir[5:0];wire [1:0] rs=ir[11:10],rt=ir[9:8],rd=ir[7:6];
 wire signed [15:0] src1=regs[rs],src2=regs[rt];wire [15:0] immediate={{8{ir[7]}},ir[7:0]};
 wire isr=(opcode==15),isjpr=isr&&(func==25),isjrl=isr&&(func==26),isrwd=isr&&(func==27),iswwd=isr&&(func==28),ishlt=isr&&(func==29);
 wire islwd=(opcode==7),isswd=(opcode==8),ismem=islwd|isswd,isjal=(opcode==10),isjump=(opcode==9)||isjal;
 wire [15:0] alu_b=(isr||opcode==0||opcode==1)?src2:immediate;
 reg [15:0] alu;reg condition;
 always @*begin
  alu=0;condition=0;
  if(isr)case(func)0:alu=src1+src2;1:alu=src1-src2;2:alu=src1&src2;3:alu=src1|src2;4:alu=~src1;5:alu=-src1;6:alu=src1<<1;7:alu=src1>>>1;default:alu=0;endcase
  else case(opcode)
   4,7,8:alu=src1+immediate;5:alu=src1|immediate;6:alu={immediate[7:0],8'b0};
   0:begin alu=src1-src2;condition=(src1!=src2);end 1:begin alu=src1-src2;condition=(src1==src2);end
   2:begin alu=src1;condition=(src1>0);end 3:begin alu=src1;condition=(src1<0);end default:alu=0;
  endcase
 end
 wire branch=(opcode<=3);wire [15:0] pc1=pc+1;
 wire [15:0] next_pc=isjump?{pc[15:12],ir[11:0]}:(isjpr||isjrl)?src1:(branch&&condition)?pc+immediate:pc1;
 wire write_enable=(isr&&(func<=7||isjrl||isrwd))||opcode==4||opcode==5||opcode==6||islwd||isjal;
 wire direct=(state==EXEC)&&!ismem&&!isrwd&&!ishlt;
 wire do_write=write_enable&&((state==WB)||direct);
 wire [1:0] write_addr=isjal?3:(isr?rd:rt);
 wire [15:0] write_data=(islwd||isrwd)?data_reg:(isjal||isjrl)?pc1:alu;
 assign readM=reset_n&&((state==FETCH)||((state==MEM)&&(islwd||isrwd)));
 assign address=(state==MEM&&ismem)?alu:pc;
 assign data=(state==MEM&&isswd)?src2:16'bz;
 assign output_port=(state==EXEC&&iswwd)?src1:16'bz;
 integer i;
 always @(posedge clk or negedge reset_n)begin
  if(!reset_n)begin state<=FETCH;pc<=0;ir<=0;data_reg<=0;num_inst<=0;for(i=0;i<4;i=i+1)regs[i]<=0;end
  else begin
   if(do_write)regs[write_addr]<=write_data;
   case(state)
    FETCH:if(inputReady)begin ir<=data;state<=EXEC;end
    EXEC:begin if(ishlt)state<=HALT;else if(ismem||isrwd)state<=MEM;else begin pc<=next_pc;num_inst<=num_inst+1;state<=FETCH;end end
    MEM:if(inputReady)begin if(islwd||isrwd)begin data_reg<=data;state<=WB;end else begin pc<=next_pc;num_inst<=num_inst+1;state<=FETCH;end end
    WB:begin pc<=next_pc;num_inst<=num_inst+1;state<=FETCH;end
    default:state<=HALT;
   endcase
  end
 end
endmodule
