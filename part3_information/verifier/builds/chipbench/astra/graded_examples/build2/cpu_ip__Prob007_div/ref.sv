// Behavioral oracle; only externally specified behavior is modeled.
module RefModule#(parameter REF_LEGACY_MAG=0, REF_CAPTURE_SIGNS=0)(
    input wire clk,
    input wire rst,
    input wire signed_div_i,
    input wire [31:0] opdata1_i,
    input wire [31:0] opdata2_i,
    input wire start_i,
    input wire annul_i,
    output logic [63:0] result_o,
    output logic ready_o);
integer phase,remaining;reg [31:0] quotient,remainder;reg [63:0] signed_result;
reg [31:0] ma,mb;reg neg_q,neg_r;
always @(posedge clk)begin
 if(rst)begin phase<=0;remaining<=0;result_o<=0;ready_o<=0;quotient<=0;remainder<=0;signed_result<=0;end
 else case(phase)
 0:begin result_o<=0;ready_o<=0;
  if(start_i && !annul_i)begin
   ma=(signed_div_i && opdata1_i[31])?-opdata1_i:opdata1_i;
   if(REF_LEGACY_MAG)ma=ma & 32'h7fffffff;
   neg_q<=signed_div_i && (opdata1_i[31]^opdata2_i[31]);neg_r<=signed_div_i && opdata1_i[31];
   mb=(signed_div_i && opdata2_i[31])?-opdata2_i:opdata2_i;
   if(mb==0)begin signed_result<=0;remaining<=1;phase<=2;end
   else begin quotient<=ma/mb;remainder<=ma%mb;remaining<=33;phase<=1;end
  end
 end
 1:begin
  if(annul_i)phase<=0;
  else if(remaining==1)begin
   signed_result<={((REF_CAPTURE_SIGNS?neg_r:(signed_div_i && opdata1_i[31]))?-remainder:remainder),((REF_CAPTURE_SIGNS?neg_q:(signed_div_i && (opdata1_i[31]^opdata2_i[31])))?-quotient:quotient)};
   phase<=3;
  end else remaining<=remaining-1;
 end
 2:phase<=3;
 3:if(start_i)begin ready_o<=1;result_o<=signed_result;end else begin ready_o<=0;result_o<=0;phase<=0;end
 endcase
end
endmodule
