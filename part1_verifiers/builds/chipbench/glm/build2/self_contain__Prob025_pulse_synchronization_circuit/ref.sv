module RefModule(
    input clk_fast, clk_slow, rst_n, data_in, output logic data_out
);
    logic flag; logic [2:0] sync; logic prev;
    always_ff @(posedge clk_fast or negedge rst_n) if(!rst_n) flag<=0; else if(data_in) flag<=~flag;
    always_ff @(posedge clk_slow or negedge rst_n) begin
        if(!rst_n) begin sync<=0; prev<=0; data_out<=0; end
        else begin sync<={sync[1:0],flag}; prev<=sync[2]; data_out <= (sync[2] != sync[1]); end
    end
endmodule
