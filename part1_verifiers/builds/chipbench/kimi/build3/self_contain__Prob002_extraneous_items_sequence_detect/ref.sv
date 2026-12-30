module RefModule(input clk,rst_n,a,output logic match);
    logic [8:0] a_tem; logic front_match,back_match;
    always @(posedge clk or negedge rst_n) begin
        if(!rst_n)begin a_tem<=0;front_match<=0;back_match<=0;match<=0;end
        else begin
            a_tem<={a_tem[7:0],a};
            front_match<=(a_tem[7:5]==3'b011);
            back_match<=({a_tem[1:0],a}==3'b110);
            match<=front_match&back_match;
        end
    end
endmodule
