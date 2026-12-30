module RefModule (input wire clk, input wire rst_n, output logic data);
logic [5:0] sh; always @(posedge clk or negedge rst_n) if(!rst_n) begin sh<=6'b001011; data<=0; end else begin data<=sh[5]; sh<={sh[4:0],sh[5]}; end
endmodule
