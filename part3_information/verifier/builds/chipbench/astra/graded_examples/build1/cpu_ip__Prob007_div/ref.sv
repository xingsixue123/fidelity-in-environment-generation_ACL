// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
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
integer state,remaining;reg [31:0] quotient,remainder;reg [63:0] corrected;
reg [31:0] magnitude1,magnitude2;
always @(posedge clk) if(rst) begin state<=0;remaining<=0;result_o<=0;ready_o<=0;quotient<=0;remainder<=0;corrected<=0;end
else case(state)
0:begin result_o<=0;ready_o<=0;if(start_i && !annul_i) begin
 magnitude1=(signed_div_i && opdata1_i[31]) ? -opdata1_i : opdata1_i;
 magnitude2=(signed_div_i && opdata2_i[31]) ? -opdata2_i : opdata2_i;
 quotient<=magnitude2==0?0:magnitude1/magnitude2;remainder<=magnitude2==0?0:magnitude1%magnitude2;
 remaining<=magnitude2==0?2:34;state<=1;end end
1:if(annul_i) begin state<=0;end else if(remaining==1) begin
 if(start_i) begin result_o<=corrected;ready_o<=1;state<=2;end else state<=0;
end else begin remaining<=remaining-1;
 if(remaining==2) corrected<={(signed_div_i && opdata1_i[31])?-remainder:remainder,(signed_div_i && (opdata1_i[31]^opdata2_i[31]))?-quotient:quotient};
end
2:if(!start_i) begin result_o<=0;ready_o<=0;state<=0;end
endcase
endmodule
