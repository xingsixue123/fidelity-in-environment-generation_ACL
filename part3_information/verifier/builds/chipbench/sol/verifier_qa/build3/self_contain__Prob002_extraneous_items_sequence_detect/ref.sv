module RefModule (input wire clk, input wire rst_n, input wire a, output logic match);
logic [8:0] sh; logic f,b; always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=0; f<=0; b<=0; match<=0; end else begin sh<={sh[7:0],a}; f<=sh[8:6]==3'b011; b<=sh[2:0]==3'b110; match<=f&&b; end
endmodule
