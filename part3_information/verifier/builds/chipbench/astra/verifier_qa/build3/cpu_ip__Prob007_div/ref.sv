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
integer state,remaining;
reg [31:0] magnitude1,magnitude2,quotient,remainder;
reg [63:0] signed_result;
always @(posedge clk)
 if(rst) begin state<=0;remaining<=0;result_o<=0;ready_o<=0;magnitude1<=0;magnitude2<=0;quotient<=0;remainder<=0;signed_result<=0;end
 else case(state)
 0:begin
  result_o<=0;ready_o<=0;
  if(start_i && !annul_i) begin
   magnitude1<=(signed_div_i && opdata1_i[31])?(~opdata1_i+1'b1):opdata1_i;
   magnitude2<=(signed_div_i && opdata2_i[31])?(~opdata2_i+1'b1):opdata2_i;
   if(opdata2_i==0) begin state<=2;signed_result<=0;end
   else begin state<=1;remaining<=32;end
  end
 end
 1:if(annul_i) begin state<=0;result_o<=0;ready_o<=0;end
   else if(remaining!=0) begin
    remaining<=remaining-1;
    quotient<=magnitude1/magnitude2;remainder<=magnitude1%magnitude2;
   end else begin
    signed_result<={(signed_div_i && opdata1_i[31])?(~remainder+1'b1):remainder,
                    (signed_div_i && (opdata1_i[31]^opdata2_i[31]))?(~quotient+1'b1):quotient};
    state<=3;
   end
 2:state<=3;
 3:if(start_i) begin ready_o<=1;result_o<=signed_result;end
   else begin ready_o<=0;result_o<=0;state<=0;end
 endcase
endmodule
