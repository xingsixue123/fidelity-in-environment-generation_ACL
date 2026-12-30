module RefModule (
    input wire clk,
    input wire rst_n,
    output logic [3:0] gray_out
);
reg phase;
reg [3:0] binary_count;
wire [3:0] next_count=binary_count+1'b1;
always @(posedge clk or negedge rst_n)
 if(!rst_n) begin phase<=0;binary_count<=0;gray_out<=0;end
 else begin
  phase<=!phase;
  if(phase) begin binary_count<=next_count;gray_out<=next_count^(next_count>>1);end
 end
endmodule
