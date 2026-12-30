// Behavioral oracle derived from the task prompt.
module RefModule (
    input wire clk,
    input wire rst_n,
    input wire valid_in,
    input wire [8-1:0] data_in,
    output logic valid_out,
    output logic [16-1:0] data_out
);
reg [7:0] previous; reg half;
always @(posedge clk or negedge rst_n) begin
 if(!rst_n) begin previous<=0; half<=0; data_out<=0; valid_out<=0; end
 else begin
  valid_out<=0;
  if(valid_in) begin
   previous<=data_in; half<=!half;
   if(half) begin data_out<={previous,data_in}; valid_out<=1; end
  end
 end
end
endmodule
