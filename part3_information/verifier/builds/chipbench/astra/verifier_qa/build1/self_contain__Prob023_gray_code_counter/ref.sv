// Reference behavior derived from prompt.txt and the owner clarifications.
module RefModule(
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out);
reg [3:0] binary_count;
reg phase;
wire [3:0] next_count=binary_count+1'b1;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin binary_count<=0; phase<=0; gray_out<=0; end
 else begin
   phase<=!phase;
   if(phase) begin binary_count<=next_count; gray_out<=next_count^(next_count>>1); end
 end
endmodule
