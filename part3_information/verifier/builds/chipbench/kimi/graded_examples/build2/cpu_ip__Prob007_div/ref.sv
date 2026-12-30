module RefModule(input clk,rst,signed_div_i,input[31:0]opdata1_i,opdata2_i,
 input start_i,annul_i,output[63:0]result_o,output reg ready_o);
localparam IDLE=0,BUSY=1,DONE=2;reg[1:0]state;reg[5:0]cnt;
reg[31:0]a,b;reg zero;reg[63:0]answer;
wire[31:0]mag1=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
wire[31:0]mag2=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;
reg[31:0]q,r;
assign result_o=ready_o?answer:64'd0;
always @(posedge clk)begin
 if(rst)begin state<=IDLE;ready_o<=0;answer<=0;cnt<=0;end
 else case(state)
  IDLE:begin ready_o<=0;answer<=0;if(start_i&&!annul_i)begin
   state<=BUSY;cnt<=0;a<=mag1;b<=mag2;zero<=(opdata2_i==0);end end
  BUSY:begin
   if(annul_i)begin state<=IDLE;ready_o<=0;answer<=0;end
   else begin
    cnt<=cnt+1'b1;
    if(!zero&&cnt==32)begin
     q=a/b;r=a%b;
     if(signed_div_i&&(opdata1_i[31]^opdata2_i[31]))q=~q+1'b1;
     if(signed_div_i&&opdata1_i[31])r=~r+1'b1;
     answer<={r,q};
    end
    if(cnt==(zero?1:33))begin
     if(start_i)begin state<=DONE;ready_o<=1;if(zero)answer<=0;end
     else begin state<=IDLE;ready_o<=0;answer<=0;end
    end
   end
  end
  DONE:if(!start_i||annul_i)begin state<=IDLE;ready_o<=0;answer<=0;end
  default:begin state<=IDLE;ready_o<=0;answer<=0;end
 endcase
end
endmodule
