// Behavioral oracle; see DECISIONS.md for timing and domain assumptions.
module RefModule(
  input wire clk,
  input wire rst_n,
  input wire valid_in,
  input wire [7:0] data_in,
  output logic valid_out,
  output logic [11:0] data_out
);
reg [7:0] saved;integer count;
always @(posedge clk or negedge rst_n) if(!rst_n) begin saved<=0;count<=0;valid_out<=0;data_out<=0;end
else begin valid_out<=0;if(valid_in) begin saved<=data_in;count<=count==2?0:count+1;
 if(count==1) begin data_out<={saved,data_in[7:4]};valid_out<=1;end
 if(count==2) begin data_out<={saved[3:0],data_in};valid_out<=1;end
end end
endmodule
