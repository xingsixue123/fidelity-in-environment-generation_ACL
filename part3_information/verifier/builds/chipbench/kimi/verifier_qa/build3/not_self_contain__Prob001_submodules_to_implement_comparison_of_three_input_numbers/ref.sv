module RefModule(input clk,rst_n,input [7:0] a,b,c,output reg [7:0] d);
    reg [7:0] minimum_pipe;
    wire [7:0] ab_min=(a<b)?a:b;
    wire [7:0] current_min=(ab_min<c)?ab_min:c;
    always @(posedge clk or negedge rst_n)begin
        if(!rst_n)begin minimum_pipe<=0;d<=0;end
        else begin minimum_pipe<=current_min;d<=minimum_pipe;end
    end
endmodule
