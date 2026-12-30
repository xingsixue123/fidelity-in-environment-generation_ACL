module RefModule(input clk,rst_n,a,output match);
    reg [8:0] a_tem;
    reg front_match,back_match;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin a_tem<=0;front_match<=0;back_match<=0;end
        else begin
            a_tem<={a_tem[7:0],a};
            front_match<=(a_tem[8:6]==3'b011);
            back_match<=(a_tem[2:0]==3'b110);
        end
    end
    assign match=rst_n && front_match && back_match;
endmodule
