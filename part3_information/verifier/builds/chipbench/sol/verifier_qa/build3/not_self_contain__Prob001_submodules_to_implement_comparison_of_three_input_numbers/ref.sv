module RefModule (input wire clk, input wire rst_n, input wire [7:0] a, input wire [7:0] b, input wire [7:0] c, output logic [7:0] d);
logic [7:0] m; always @(posedge clk or negedge rst_n) if(!rst_n) begin m<=0;d<=0;end else begin m<=(a<b?(a<c?a:c):(b<c?b:c));d<=m;end
endmodule
