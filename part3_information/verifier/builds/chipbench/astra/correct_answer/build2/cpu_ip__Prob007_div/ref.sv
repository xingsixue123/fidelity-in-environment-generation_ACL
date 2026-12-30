`timescale 1ns/1ps
// Behavioral oracle; sampled outputs use pre-edge state.
module RefModule (
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [31:0] opdata1_i,
    input wire [31:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output logic [63:0] result_o,
    output logic ready_o
);

integer state,age,latency;
reg [31:0] magnitude_q,magnitude_r,dividend,divisor;
reg [63:0] corrected;
always @(posedge clk)begin
 if(rst)begin state<=0;age<=0;latency<=0;result_o<=0;ready_o<=0;corrected<=0;magnitude_q<=0;magnitude_r<=0;dividend<=0;divisor<=0;end
 else case(state)
  0:begin
   ready_o<=0;result_o<=0;
   if(start_i)begin
    dividend=(signed_div_i && opdata1_i[31])?-opdata1_i:opdata1_i;
    divisor=(signed_div_i && opdata2_i[31])?-opdata2_i:opdata2_i;
    magnitude_q<=divisor==0?0:dividend/divisor;
    magnitude_r<=divisor==0?0:dividend%divisor;
    latency<=divisor==0?2:34;age<=1;state<=1;
   end
  end
  1:if(annul_i)begin state<=0;ready_o<=0;result_o<=0;end
    else if(age==latency)begin
     if(start_i)begin result_o<=latency==2?64'd0:corrected;ready_o<=1;state<=2;end
     else begin state<=0;ready_o<=0;result_o<=0;end
    end else begin
     age<=age+1;
     if(age==latency-1)corrected<={
       (signed_div_i && opdata1_i[31])?-magnitude_r:magnitude_r,
       (signed_div_i && (opdata1_i[31]^opdata2_i[31]))?-magnitude_q:magnitude_q};
    end
  2:if(!start_i || annul_i)begin state<=0;ready_o<=0;result_o<=0;end
 endcase
end
endmodule
