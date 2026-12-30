module RefModule(
    input clk, rst_n, set, boost, input [9:0] money,
    output logic [9:0] remain, output logic yellow, red
);
    always_ff @(posedge clk or negedge rst_n) begin
        if(!rst_n) begin remain<=0; yellow<=0; red<=1; end
        else begin
            if(set) remain <= remain + money;
            else if (boost) begin if(remain>=2) remain<=remain-2; end
            else if(remain>=1) remain<=remain-1;
            yellow <= (remain>0 && remain<10);
            red <= (remain < (boost ? 2 : 1));
        end
    end
endmodule
