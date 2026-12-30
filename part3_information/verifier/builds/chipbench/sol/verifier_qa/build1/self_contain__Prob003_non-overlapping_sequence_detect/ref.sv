module RefModule(input wire clk,
input wire rst_n,
input wire data,
output logic match,
output logic not_match);
reg [2:0] count; reg [5:0] bits_; always @(posedge clk or negedge rst_n) if(!rst_n) begin count<=0; bits_<=0; match<=0; not_match<=0; end else begin match<=0; not_match<=0; bits_<={bits_[4:0],data}; if(count==5) begin count<=0; match<=({bits_[4:0],data}==6'b011100); not_match<=({bits_[4:0],data}!=6'b011100); end else count<=count+1'b1; end
endmodule
