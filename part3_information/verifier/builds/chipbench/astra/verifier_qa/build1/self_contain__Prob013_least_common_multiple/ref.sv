// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    input wire [7:0] A,
    input wire [7:0] B,
    input wire vld_in,
    output logic [15:0] lcm_out,
    output logic [7:0] mcd_out,
    output logic vld_out);
reg [7:0] a_work,b_work;
reg [15:0] product;
integer state;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin state<=0; a_work<=0; b_work<=0; product<=0; lcm_out<=0; mcd_out<=0; vld_out<=0; end
 else begin
   vld_out<=0;
   case(state)
    0: if(vld_in) begin a_work<=A; b_work<=B; product<=A*B; state<=1; end
    1: if(a_work==b_work) state<=2;
       else if(a_work>b_work) a_work<=a_work-b_work;
       else b_work<=b_work-a_work;
    2: begin mcd_out<=a_work; lcm_out<=product/a_work; vld_out<=1; state<=0; end
   endcase
 end
endmodule
