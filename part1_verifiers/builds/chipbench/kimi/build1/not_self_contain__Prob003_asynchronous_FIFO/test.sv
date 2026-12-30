module tb;
    logic wclk=0,rclk=0,wrstn=0,rrstn=0,winc=0,rinc=0;logic [7:0] wdata=0;wire rwf,rre, dwf,dre;wire [7:0] rr,dr;
    integer errors=0,samples=0,i;always #5 wclk=~wclk;always #7 rclk=~rclk;
    RefModule r(.*,.wfull(rwf),.rempty(rre),.rdata(rr));TopModule d(.*,.wfull(dwf),.rempty(dre),.rdata(dr));
    task check;begin #1;samples=samples+1;if({rwf,rre,rr}!=={dwf,dre,dr})errors=errors+1;end endtask
    always @(posedge wclk)check();always @(posedge rclk)check();
    initial begin
        repeat(3)@(negedge wclk);wrstn=1;rrstn=1;
        for(i=0;i<10000;i=i+1)begin
            @(negedge wclk);winc=$urandom;wdata=$urandom;if(i%1700==0)wrstn=0;else wrstn=1;
        end
    end
    initial begin
        #20;forever begin @(negedge rclk);rinc=$urandom;if($urandom%1700==0)rrstn=0;else rrstn=1;end
    end
    initial begin #16000;$finish;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
