module RefModule(input clk, input rst_n, input data, output logic match, output logic not_match);
reg [5:0] sh; reg [2:0] n; always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=0;n<=0;match<=0;not_match<=0;end else begin sh<={sh[4:0],data};match<=0;not_match<=0;if(n==5) begin match<={sh[4:0],data}==6'b011100;not_match<={sh[4:0],data}!=6'b011100;n<=0;end else n<=n+1'b1;end
endmodule
