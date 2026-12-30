module RefModule(input clk,rst,signed_div_i,input [31:0] opdata1_i,opdata2_i,input start_i,annul_i,
 output [63:0] result_o,output reg ready_o);
 localparam IDLE=0,BUSY=1,DONE=2;reg [1:0] state;reg [5:0] count;
 reg [32:0] dividend;reg [31:0] divisor,remainder,quotient,saved_remainder,saved_quotient;
 reg negative_q,negative_r,zero_divide;
 wire [5:0] next_count=count+1;
 wire [32:0] shifted={remainder,dividend[31]};
 wire subtract=shifted>={1'b0,divisor};
 wire [31:0] abs1=(signed_div_i&&opdata1_i[31])?(~opdata1_i+1):opdata1_i;
 wire [31:0] abs2=(signed_div_i&&opdata2_i[31])?(~opdata2_i+1):opdata2_i;
 assign result_o=ready_o?{saved_remainder,saved_quotient}:0;
 always @(posedge clk)begin
  if(rst)begin state<=IDLE;count<=0;ready_o<=0;dividend<=0;divisor<=0;remainder<=0;quotient<=0;saved_remainder<=0;saved_quotient<=0;negative_q<=0;negative_r<=0;zero_divide<=0;end
  else case(state)
   IDLE:if(start_i&&!annul_i)begin state<=BUSY;count<=0;ready_o<=0;dividend<={1'b0,abs1};divisor<=abs2;remainder<=0;quotient<=0;negative_q<=signed_div_i&&(opdata1_i[31]^opdata2_i[31]);negative_r<=signed_div_i&&opdata1_i[31];zero_divide<=(opdata2_i==0);end
   BUSY:begin
    if(annul_i)begin state<=IDLE;ready_o<=0;end
    else begin
     count<=next_count;
     if(!zero_divide&&next_count<=32)begin
      dividend<={dividend[31:0],1'b0};
      if(subtract)begin remainder<=shifted[31:0]-divisor;quotient<={quotient[30:0],1'b1};end
      else begin remainder<=shifted[31:0];quotient<={quotient[30:0],1'b0};end
     end
     if(!zero_divide&&next_count==33)begin saved_quotient<=negative_q?(~quotient+1):quotient;saved_remainder<=negative_r?(~remainder+1):remainder;end
     if(next_count==(zero_divide?2:34))begin
      if(start_i)begin
       if(zero_divide)begin saved_quotient<=0;saved_remainder<=0;end
       state<=DONE;ready_o<=1;
      end else begin state<=IDLE;ready_o<=0;end
     end
    end
   end
   DONE:if(!start_i||annul_i)begin state<=IDLE;ready_o<=0;end
   default:begin state<=IDLE;ready_o<=0;end
  endcase
 end
endmodule
