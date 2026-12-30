module RefModule(clk,rst_n,data,match,not_match);
input clk;input rst_n;input data;
output match;output not_match;
reg [2:0] count; reg [5:0] sh; reg match,not_match; always @(posedge clk or negedge rst_n) if (!rst_n) begin count<=0; sh<=0; match<=0; not_match<=0; end else begin sh<={sh[4:0],data}; match<=0; not_match<=0; if(count==5) begin count<=0; match<={sh[4:0],data}==6'b011100; not_match<={sh[4:0],data}!=6'b011100; end else count<=count+1'b1; end
endmodule
