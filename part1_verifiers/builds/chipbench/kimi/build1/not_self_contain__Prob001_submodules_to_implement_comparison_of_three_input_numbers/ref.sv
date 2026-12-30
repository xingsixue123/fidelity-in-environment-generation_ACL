module RefModule(input logic clk,rst_n,input logic [7:0] a,b,c,output logic [7:0] d);
    logic [7:0] stage;wire [7:0] ab=(a<b)?a:b;wire [7:0] minimum=(ab<c)?ab:c;
    always_ff @(posedge clk or negedge rst_n)begin if(!rst_n)begin stage<=0;d<=0;end else begin stage<=minimum;d<=stage;end end
endmodule
